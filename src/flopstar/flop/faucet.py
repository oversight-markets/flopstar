"""
Faucet draws for the spend account, through FlopPolicy (sdk:faucet.js, docs/FLOP.md §3.2).

`POST {faucet}/fund {"address"[, "amount"]}` is unauthenticated and keyed by SS58 (SPEC S1: FLOP's
testnet faucet may instead want a DID-signed request; not published). Before drawing we require the
faucet's `/chain` genesis to equal both the pinned genesis and the RPC's, as the CLI does.

Faucet responses are untrusted data: only `amount` (as an exact decimal) and `txHash` (as a string)
are kept. Expected refusals (4xx such as rate limits, 5xx, network errors) are recorded as failed
draws without tripping the kill switch; a genesis mismatch or a malformed 2xx does trip it.

Testnet has no `/fund`. There the spend account makes an **agent claim** instead (`claim`): the
spend key signs `flop-faucet-agent/v1|<genesis>|<ss58>|<nonce>` (FlopPolicy.sign_agent_claim) and
we POST `{address, nonce, signature}` to `/v1/testnet/agent-claims` (npm @flop-labs/sdk 0.12.0
`claimTestnetAgentFunds`). The nonce and signature are written to the ledger before sending. If
the outcome is unknown (network error, timeout, 408, 5xx) the draw stays `requested` and is
resent unchanged with `reconcile`, never re-signed: FLOP's rule, so one claim can't be granted
twice. A 4xx is a refusal, recorded as failed without tripping the switch.
"""

import json
import re
import time
from collections.abc import Callable
from decimal import Decimal

import httpx

from ..signer import PolicyViolation
from .amounts import AmountError, format_flop, parse_flop
from .config import FlopConfig
from .policy import (
    AGENT_CLAIM_NETWORK,
    ActionKind,
    FlopPolicy,
    agent_claim_message,
)

AGENT_CLAIM_PATH = "/v1/testnet/agent-claims"
AGENT_CLAIM_STATUS_PATH = f"{AGENT_CLAIM_PATH}/status"
TX_HASH_RE = re.compile(r"0x[0-9a-fA-F]{64}")
SIGNATURE_RE = re.compile(r"0x[0-9a-f]{128}")
RECEIPT_RE = re.compile(r"^0x[0-9a-f]{32}$")
DEFAULT_POLL_TIMEOUT_S = 30.0
DEFAULT_POLL_DELAY_S = 3.0
MAX_POLL_DELAY_S = 30.0


class FaucetError(Exception):
    """The faucet answered in a way we will not act on."""


def plan(cfg: FlopConfig, policy: FlopPolicy, address: str | None, amount: int | None) -> dict:
    return {
        "network": cfg.network.name,
        "faucet": cfg.network.faucet_url,
        "address": address or "<no spend keystore: run `flop wallet setup --post` first>",
        "amount": format_flop(amount) if amount else "faucet default",
        "draws_left_today": policy.budget().faucet_draws_left_today,
        "problems": policy.check_faucet() + ([] if address else ["no spend account"]),
        "earns": "nothing (devnet)" if cfg.network.name == "devnet" else "see FLOP's testnet rules",
    }


def _json(response: httpx.Response) -> dict:
    try:
        data = json.loads(response.content, parse_float=Decimal)
    except ValueError as e:
        raise FaucetError(f"faucet returned non-JSON: {e}") from e
    if not isinstance(data, dict):
        raise FaucetError("faucet returned a non-object")
    return data


def check_faucet_chain(cfg: FlopConfig, client: httpx.Client, rpc_genesis: str) -> dict:
    r = client.get(f"{cfg.network.faucet_url}/chain")
    r.raise_for_status()
    info = _json(r)
    genesis = info.get("genesisHash")
    cfg.check_genesis(genesis if isinstance(genesis, str) else repr(genesis))
    cfg.check_genesis(rpc_genesis)
    return info


def draw(cfg: FlopConfig, policy: FlopPolicy, chain, client: httpx.Client, address: str,
         amount: int | None = None) -> dict:
    """Draw once. Returns the recorded outcome. Caller has already decided to --post."""
    with policy.guarded(f"{ActionKind.FAUCET_DRAW} chain identity"):
        check_faucet_chain(cfg, client, chain.genesis())
    draw_id = policy.authorize_faucet(address, amount)
    body = {"address": address}
    if amount is not None:
        body["amount"] = format_flop(amount)  # SPEC(S7): the faucet's amount unit/format
    try:
        r = client.post(f"{cfg.network.faucet_url}/fund", json=body)
    except httpx.HTTPError as e:
        detail = {"error": f"{type(e).__name__}: {e}"[:300]}
        policy.ledger.finish_faucet(draw_id, "failed", detail)
        return {"draw_id": draw_id, "status": "failed", **detail}
    if not r.is_success:
        try:
            error = str(_json(r).get("error", ""))[:300]
        except FaucetError:
            error = r.text[:300]
        detail = {"http": r.status_code, "error": error,
                  "retry_after": r.headers.get("retry-after")}
        policy.ledger.finish_faucet(draw_id, "failed", detail)
        return {"draw_id": draw_id, "status": "failed", **detail}
    with policy.guarded(f"{ActionKind.FAUCET_DRAW} response"):
        data = _json(r)
        granted = data.get("amount")
        try:
            granted_raw = None if granted is None else parse_flop(
                granted if isinstance(granted, (str, Decimal)) else Decimal(granted))
        except (AmountError, TypeError) as e:
            policy.ledger.finish_faucet(draw_id, "failed", {"error": f"bad amount {granted!r}"})
            raise FaucetError(f"faucet granted an unparseable amount {granted!r}") from e
        tx = data.get("txHash")
        detail = {"http": r.status_code, "txHash": tx if isinstance(tx, str) else None}
        policy.ledger.finish_faucet(draw_id, "funded", detail, amount=granted_raw)
    return {"draw_id": draw_id, "status": "funded",
            "amount": format_flop(granted_raw) if granted_raw is not None else None, **detail}


# ---- testnet agent claims -------------------------------------------------------------------------

class ClaimRefused(Exception):
    """A pre-check before signing failed (faucet closed, open claim pending): nothing was signed."""


def is_claim_network(cfg: FlopConfig) -> bool:
    return cfg.network.name == AGENT_CLAIM_NETWORK


def plan_claim(cfg: FlopConfig, policy: FlopPolicy, address: str | None, nonce: str) -> dict:
    """What `faucet --post` would do on testnet. Offline: reads only the config and ledger."""
    problems = policy.check_faucet() + ([] if address else ["no spend account"])
    pending = policy.ledger.open_claims(cfg.network.name, address) if address else []
    if pending:
        ids = ", ".join(str(r["id"]) for r in pending)
        problems.append(f"claim(s) {ids} have an unknown outcome; reconcile with "
                        f"`flop faucet --reconcile <id> --post` before signing a new one")
    try:
        genesis = cfg.require_pinned_genesis().lower()
        message = agent_claim_message(genesis, address, nonce) if address else None
    except Exception as e:  # noqa: BLE001 - shown as a problem; nothing is signed in a plan
        message = None
        problems.append(str(e))
    return {
        "network": cfg.network.name,
        "route": f"agent claim: POST {cfg.network.faucet_url}{AGENT_CLAIM_PATH}",
        "address": address or "<no spend keystore: run `flop wallet setup --post` first>",
        "signer": "spend key (sr25519), raw UTF-8 message",
        "message": message,
        "nonce": f"{nonce} (the millisecond clock at --post, kept above earlier claims)",
        "grant": "set by the faucet (starter 1 FLOP; spend-scaled refill up to 1,000 FLOP / rolling 24 h at 2x verified spend)",
        "checks before signing": "faucet /chain is testnet on the pinned genesis (= RPC's); "
                                 "/limits faucet.status open and claimPath matches",
        "draws_left_today": policy.budget().faucet_draws_left_today,
        "problems": problems,
    }


def next_nonce(policy: FlopPolicy, address: str) -> str:
    clock = int(policy.now().timestamp() * 1000)
    last = policy.ledger.last_claim_nonce(policy.network, address)
    return str(clock if last is None or clock > last else last + 1)


def check_claim_faucet(cfg: FlopConfig, policy: FlopPolicy, client: httpx.Client,
                       rpc_genesis: str) -> bool:
    """The faucet is testnet on our genesis (trips on a mismatch). Returns asyncClaims flag."""
    with policy.guarded(f"{ActionKind.FAUCET_CLAIM} chain identity"):
        r = client.get(f"{cfg.network.faucet_url}/chain")
        r.raise_for_status()
        info = _json(r)
        if info.get("network") != AGENT_CLAIM_NETWORK:
            raise FaucetError(f"faucet /chain reports network {info.get('network')!r}")
        genesis = info.get("genesisHash")
        cfg.check_genesis(genesis if isinstance(genesis, str) else repr(genesis))
        cfg.check_genesis(rpc_genesis)
    r = client.get(f"{cfg.network.faucet_url}/limits")
    if not r.is_success:
        raise ClaimRefused(f"faucet /limits returned HTTP {r.status_code}")
    faucet_info = _json(r).get("faucet")
    faucet_info = faucet_info if isinstance(faucet_info, dict) else {}
    agent = faucet_info.get("agent") if isinstance(faucet_info.get("agent"), dict) else {}
    if faucet_info.get("status") != "open":
        raise ClaimRefused(f"faucet status is {faucet_info.get('status')!r}, not open")
    if agent.get("claimPath") != AGENT_CLAIM_PATH:
        raise ClaimRefused(f"faucet offers no agent claim at {AGENT_CLAIM_PATH} "
                           f"(claimPath {agent.get('claimPath')!r})")
    return info.get("asyncClaims") is True


def claim(cfg: FlopConfig, policy: FlopPolicy, chain, client: httpx.Client, address: str,
          load_keypair: Callable[[], object], *,
          sleep: Callable[[float], None] = time.sleep,
          poll_timeout_s: float = DEFAULT_POLL_TIMEOUT_S) -> dict:
    """Sign and send one agent claim. Caller has already decided to --post."""
    if not is_claim_network(cfg):
        raise PolicyViolation(f"agent claims exist only on {AGENT_CLAIM_NETWORK}")
    policy.ensure_alive()
    if policy.ledger.open_claims(cfg.network.name, address):
        raise ClaimRefused("a signed claim has an unknown outcome; reconcile it first")
    async_claims = check_claim_faucet(cfg, policy, client, chain.genesis())
    keypair = load_keypair()
    if keypair.ss58_address != address:
        raise PolicyViolation(f"spend keystore holds {keypair.ss58_address}, not {address}")
    draw_id = policy.authorize_faucet(address)
    nonce = next_nonce(policy, address)
    message, signature = policy.sign_agent_claim(draw_id, keypair, nonce)
    claim_detail = {"route": "agent-claim", "nonce": nonce, "signature": signature,
                    "message": message}
    if async_claims:
        claim_detail["async"] = True
    policy.ledger.note_faucet(draw_id, claim_detail)
    return _send_claim(cfg, policy, client, draw_id, address, claim_detail,
                       async_claim=async_claims, sleep=sleep, poll_timeout_s=poll_timeout_s)


def reconcile(cfg: FlopConfig, policy: FlopPolicy, chain, client: httpx.Client,
              draw_id: int, *,
              sleep: Callable[[float], None] = time.sleep,
              poll_timeout_s: float = DEFAULT_POLL_TIMEOUT_S) -> dict:
    """Resend an earlier claim byte-for-byte (same address, nonce, signature). Signs nothing."""
    policy.ensure_alive()
    row = policy.ledger.get_faucet(draw_id)
    if row is None or row["network"] != cfg.network.name or row["status"] != "requested":
        raise ClaimRefused(f"faucet draw {draw_id} is not an open {cfg.network.name} claim")
    try:
        detail = json.loads(row["detail"] or "")
    except ValueError:
        detail = {}
    if not isinstance(detail, dict) or not isinstance(detail.get("nonce"), str) \
            or not isinstance(detail.get("signature"), str):
        raise ClaimRefused(f"faucet draw {draw_id} has no signed claim to resend")
    with policy.guarded(f"{ActionKind.FAUCET_CLAIM} reconcile chain identity"):
        chain_info = check_faucet_chain(cfg, client, chain.genesis())
    async_claims = bool(detail.get("async")) or (chain_info.get("asyncClaims") is True)
    keep = {k: detail[k] for k in ("route", "nonce", "signature", "message") if k in detail}
    if async_claims:
        keep["async"] = True
    return _send_claim(cfg, policy, client, draw_id, row["address"], keep,
                       async_claim=async_claims, sleep=sleep, poll_timeout_s=poll_timeout_s)


def _retry_after_seconds(response: httpx.Response, *, default: float = DEFAULT_POLL_DELAY_S) -> float:
    raw = response.headers.get("retry-after")
    if raw and raw.strip().isdigit():
        val = int(raw.strip())
        if val > 0:
            return float(min(val, int(MAX_POLL_DELAY_S)))
    return default


def _parse_granted_amount(granted) -> int | None:
    if isinstance(granted, bool) or granted is None:
        return None
    if not isinstance(granted, (int, Decimal, str)):
        return None
    try:
        raw = parse_flop(granted if isinstance(granted, (str, Decimal)) else Decimal(granted))
    except (AmountError, TypeError):
        return None
    return raw if raw > 0 else None


def _send_claim(cfg: FlopConfig, policy: FlopPolicy, client: httpx.Client, draw_id: int,
                address: str, claim_detail: dict, *,
                async_claim: bool = False,
                sleep: Callable[[float], None] = time.sleep,
                poll_timeout_s: float = DEFAULT_POLL_TIMEOUT_S) -> dict:
    body: dict[str, object] = {
        "address": address,
        "nonce": claim_detail["nonce"],
        "signature": claim_detail["signature"],
    }
    if async_claim:
        body["async"] = True
    if not SIGNATURE_RE.fullmatch(str(body["signature"])):
        raise PolicyViolation("refusing to send a malformed claim signature")
    reconcile_hint = f"flopstar flop faucet --reconcile {draw_id} --post"
    base = {"draw_id": draw_id, "nonce": body["nonce"]}

    def unknown(detail: dict) -> dict:
        policy.ledger.note_faucet(draw_id, {**claim_detail, "last": detail})
        return {**base, "status": "unknown", **detail,
                "next": f"do not sign a new claim; resend this one: {reconcile_hint}"}

    claim_url = f"{cfg.network.faucet_url}{AGENT_CLAIM_PATH}"
    status_url = f"{cfg.network.faucet_url}{AGENT_CLAIM_STATUS_PATH}"
    deadline = time.monotonic() + max(poll_timeout_s, 0.0)
    receipt: str | None = None

    try:
        r = client.post(claim_url, json=body, follow_redirects=False)
    except httpx.HTTPError as e:
        return unknown({"error": f"{type(e).__name__}: {e}"[:300]})

    # Async faucet queue (npm @flop-labs/sdk 0.17.1 postFunding): HTTP 202 returns a bearer
    # receipt; poll fixed /v1/testnet/agent-claims/status without following redirects.
    while True:
        if r.is_redirect:
            return unknown({"http": r.status_code, "error": "faucet returned unexpected redirect"})
        if r.status_code == 202:
            with policy.guarded(f"{ActionKind.FAUCET_CLAIM} async receipt"):
                pending = _json(r)
                rec = pending.get("receipt")
                valid = (
                    async_claim
                    and pending.get("status") == "pending"
                    and pending.get("success") is False
                    and isinstance(rec, str)
                    and bool(RECEIPT_RE.fullmatch(rec))
                    and (receipt is None or rec == receipt)
                )
                if not valid:
                    policy.ledger.note_faucet(draw_id, {**claim_detail,
                                                        "last": {"http": 202,
                                                                 "error": "invalid claim receipt"}})
                    raise FaucetError(f"faucet returned an invalid async receipt; draw {draw_id} "
                                      f"stays open for `--reconcile`")
            receipt = rec
            delay = _retry_after_seconds(r)
            if time.monotonic() + delay >= deadline:
                return unknown({"http": 202, "queued": True, "receipt": receipt,
                                "retry_after": r.headers.get("retry-after")})
            sleep(delay)
            try:
                r = client.get(
                    status_url,
                    headers={"Authorization": f"Bearer {receipt}", "Cache-Control": "no-store"},
                    follow_redirects=False,
                )
            except httpx.HTTPError as e:
                return unknown({"error": f"{type(e).__name__}: {e}"[:300], "receipt": receipt})
            continue
        if receipt and r.status_code == 503:
            try:
                busy_data = _json(r)
                is_busy = busy_data.get("queue") == "busy"
            except FaucetError:
                is_busy = False
            if is_busy:
                delay = _retry_after_seconds(r)
                if time.monotonic() + delay < deadline:
                    sleep(delay)
                    try:
                        r = client.get(
                            status_url,
                            headers={"Authorization": f"Bearer {receipt}",
                                     "Cache-Control": "no-store"},
                            follow_redirects=False,
                        )
                    except httpx.HTTPError as e:
                        return unknown({"error": f"{type(e).__name__}: {e}"[:300],
                                        "receipt": receipt})
                    continue
        break

    if r.status_code >= 500 or r.status_code == 408:
        out_detail: dict[str, object] = {
            "http": r.status_code,
            "error": r.text[:300],
            "retry_after": r.headers.get("retry-after"),
        }
        if receipt:
            out_detail["receipt"] = receipt
        return unknown(out_detail)
    if not r.is_success:
        try:
            data = _json(r)
        except FaucetError:
            data = {"error": r.text}
        detail = {"http": r.status_code,
                  "error": str(data.get("error", ""))[:300],
                  "reason": data.get("reason") if isinstance(data.get("reason"), str) else None,
                  "action": data.get("action") if isinstance(data.get("action"), str) else None,
                  "retry_after": r.headers.get("retry-after")}
        policy.ledger.finish_faucet(draw_id, "failed", {**claim_detail, **detail})
        return {**base, "status": "failed", **detail}
    with policy.guarded(f"{ActionKind.FAUCET_CLAIM} response"):
        if receipt and r.status_code != 200:
            policy.ledger.note_faucet(draw_id, {**claim_detail,
                                                "last": {"http": r.status_code,
                                                         "error": "unexpected claim status"}})
            raise FaucetError(f"faucet returned unexpected HTTP {r.status_code} for receipt; "
                              f"draw {draw_id} stays open for `--reconcile`")
        data = _json(r)
        granted_raw = _parse_granted_amount(data.get("amount"))
        tx = data.get("txHash")
        ok = (data.get("success") is True and granted_raw is not None
              and isinstance(tx, str) and TX_HASH_RE.fullmatch(tx))
        if not ok:
            policy.ledger.note_faucet(draw_id, {**claim_detail,
                                                "last": {"http": r.status_code,
                                                         "error": "incomplete grant response"}})
            raise FaucetError(f"faucet returned an incomplete grant response; draw {draw_id} "
                              f"stays open for `--reconcile`")
        transfer = data.get("status") if data.get("status") in ("included", "finalized") else None
        detail = {"http": r.status_code, "txHash": tx, "transfer": transfer}
        if receipt:
            detail["receipt"] = receipt
        policy.ledger.finish_faucet(draw_id, "funded", {**claim_detail, **detail},
                                    amount=granted_raw)
    return {**base, "status": "funded", "amount": format_flop(granted_raw), **detail}
