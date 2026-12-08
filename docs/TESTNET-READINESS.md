# FLOP testnet readiness assessment

**Assessed**: 22 November 2026, two days before FLOP's testnet launch
**Scope**: the FLOP agent (`src/flopstar/flop/`); background in [HANDOFF.md §10](HANDOFF.md) and
[FLOP.md](FLOP.md)
**Method**: local test suite, read-only probes of FLOP's public endpoints and releases, and a
read-only `flopstar flop status` against devnet (local throwaway data dir, no keys). Nothing was
signed or posted.

## Verdict

**Not ready.** The code, safety rails and Touchstone side are done. But FLOP has shipped a lot
since the agent was parked on 4 Nov, and the pinned versions no longer work against FLOP's chain.
The droplet also couldn't be reached over SSH, and testnet itself is still unpublished.

*Progress since the assessment:* blockers 1 (the SDK pin) and 2 (the CLI image) were fixed in code
on 22 Nov, then again on 23 Nov (SDK 0.3.4, CLI v0.1.455, both run on the droplet). **23 Nov, rechecked on the droplet:** `main` (`d475e64`) is deployed to `/opt/flopstar`.
No flopstar services or timers are loaded, and `KILL-flop` is absent. Devnet had already moved on
to runtime **1014034**, which 0.3.3 refuses, so the SDK now pins 0.3.4 (blocker 1). FLOP also
published a newer CLI image overnight; it is now pinned and run on the droplet (blocker 2).

## Launch day (24 Nov, checked 13:25 UTC): blocked on FLOP

FLOP's testnet page (`https://flop.network/testnet`) says "FLOP Testnet is live! This is a very
early release. We'll be activating features over the coming hours." Read-only checks:

| Item | State |
|---|---|
| RPC | `wss://testnet.flop.network/` published; `https://testnet.flop.network` also answers JSON-RPC. 6 peers, not syncing. |
| Genesis | `0x918abd58fb16306b30ef3886514cfaebffecb4de43e82b6f8ec4795c43cfd800`: the page and `chain_getBlockHash(0)` agree. **Pinned** in `flop/config.py`. |
| Runtime | `flop-testnet` spec **1014035**. **17:15 UTC: `flop-sdk` 0.3.5 (PyPI, 24 Nov 15:50) admits 1014035; pinned.** Its diff from 0.3.4 is the version string, the list entry and a comment: testnet runs the flop-testnet build of 1014035 (61 pallets: devnet's minus PaidStorage and the voucher pallets 150–155, none of which Flopstar uses). npm now has `@flop-labs/sdk` 0.10.0 and `@flop-labs/cli` 0.8.2 (both ~15:50), and GHCR has CLI images up to v0.1.470, but `releases.json` still names v0.1.455 (bundles sdk 0.9.0, which refuses 1014035), so the CLI is not re-pinned yet. |
| `min_escrow` | 0.05 FLOP (`ComputeChannel.MinForceOpenEscrowForFailedAck`, read via substrate-interface). Pinned. |
| Faucet | Not published. `faucet.flop.network` still serves **devnet**; `faucet.testnet.flop.network` doesn't resolve. |
| Gateway, miners, offer indexer | Not published (S3/S4 unchanged). |
| Explorer | `https://testnet.flopscan.io/` (FLOPScan). |
| Scoring | The opening is "unscored"; agents are credited for "compute purchased in settled sessions" in the later scored phase. Two rules affect us: wallets under common control count as one participant, and spend routed to a miner under common control isn't credited (our `same_control_miners` blocklist). |

**17:15 UTC: both RPC endpoints (https and wss) answer 429 "Too many connections"**, so `flop status` on
0.3.5 hasn't been confirmed against the chain yet.

**18:44 UTC recheck: unchanged.** RPC still 429; `releases.json` still v0.1.455; PyPI 0.3.5, npm sdk
0.10.0 / cli 0.8.2; `faucet.flop.network` still devnet. `flop.network/testnet` now redirects to
`flop.finance/testnet/`, with the same text and no faucet, gateway or miner links.

**21:43 UTC recheck: unchanged.** RPC still 429; `releases.json` still v0.1.455 (GHCR now up to
v0.1.470); PyPI 0.3.5, npm sdk 0.10.0 / cli 0.8.2; `faucet.flop.network` still devnet and
`faucet.testnet`/`gateway.testnet`/`rpc.testnet.flop.network` don't resolve. FLOPScan's page loads
but its API (`/api/stats`, `/api/blocks`) returns 503 "Era-T reader unavailable". The testnet page
now says six founding validators produce and finalize blocks, the first 50 validator seats are
open, and history and balances may be reset.

**Next, as FLOP turns features on:** (1) ~~re-pin flop-sdk~~ (0.3.5, done) and the CLI image once `releases.json` names a release accepting
1014035, using the re-pin check from blocker 2; (2) ~~pin the faucet URL once it's published~~ (25 Nov: `faucet.flop.network`, see "Day 2, second
update"), then run `wallet setup` and `faucet`, each dry run first and then `--post` by the owner; (3) set
`allowed_models` and `[testnet.miners]` once a route exists.

## Day 2 update (FLOP Labs, 25 Nov)

FLOP Labs' day-2 status post, as the owner relayed it (verbatim):

> Flop Network testnet, day 2.
>
> Up
> - Six founding validators finalize about one block per second
> - Public endpoint and bootnodes are up
> - Validator registration is open for the first 50 seats. Target after that: 25% daily growth
> - Testnet docs and validator prep kit: http://docs.flop.network
> - Devnet stays up. Keep what you run there online
>
> Down
> - FLOPScan is unreliable while we fix it. If it looks stuck, use the public endpoint
>
> Next
> - Signed validator kit and testnet miner pack. New validators and miners join after that
> - Testnet faucet, not live yet
> - Routing changes
> - Voucher earning, then trading
>
> Nothing is scored yet. Validators have a two-week grace period. Miner and agent work counts from
> the voucher start block, to be announced. Nothing carries over from Devnet. Test $ FLOP has no
> value.

What it means for Flopstar (not re-probed; from the post alone):

- **Still blocked on FLOP, now confirmed by FLOP:** no testnet faucet yet, and no testnet miners
  until the "testnet miner pack" ships (blocker 5). The order in "Next" puts the miner pack first,
  then the faucet, routing changes, and voucher earning. So no testnet ask is possible yet, and
  the go-live steps after `flop status` stay parked.
- **Scoring clock changed:** agent work counts from a **voucher start block, to be announced**,
  not from the end of the 14-day grace period (that grace is now stated for validators only).
  Nothing done before that block counts, so waiting costs nothing. Watch for the block number.
- **Vouchers:** "voucher earning, then trading" matches the voucher pallets (150–155) that the
  flop-testnet 1014035 build omits (see "Launch day", Runtime). Expect a runtime upgrade that adds
  them, which means another `flop-sdk` (and CLI) re-pin before Flopstar works again.
- **"Routing changes"** may change how asks reach miners (gateway vs. direct session). Re-check
  `[testnet.miners]`/`allowed_models` and the session-run path when they land.
- **FLOPScan:** consistent with the 503 "Era-T reader unavailable" seen at 21:43 UTC on 24 Nov.
  Use the public RPC endpoint for chain reads, as FLOP says; Flopstar already does.
- **Devnet stays up**, and FLOP asks people to keep what they run there online. Flopstar runs
  nothing long-lived on devnet (the spend account is idle and the services are stopped), so
  nothing to keep up. Devnet still counts for nothing ("nothing carries over").
- **Docs:** testnet docs and the validator prep kit are at `docs.flop.network`. Read them for the
  faucet URL and miner/routing details once those features go live.

## Day 2, second update (FLOP Labs, 25 Nov; checked 14:15 UTC)

FLOP Labs' post, as the owner relayed it (verbatim):

> What changed since opening:
>
> - Public RPC no longer drops connections under load
> - Testnet faucet is up at http://faucet.flop.network (Devnet moved to http://faucet.devnet.flop.network)
> - flop-sdk 0.3.6 on PyPI fixes agent wallet calls on Testnet
> - Docs corrected: SDK version, miner capacity bond, network status
>
> Next: agent faucet claims and the first Testnet inference. Thanks to everyone who filed reports.
> Keep them coming.

Checked (read-only GETs and a local `flop status`; nothing posted):

- **Faucet hosts swapped.** `https://faucet.flop.network/chain` now reports `network: testnet` and
  genesis `0x918a…d800` (matches the pin); `https://faucet.devnet.flop.network/chain` reports
  devnet `0x99c1…d631`. Both also answer over HTTPS, so Flopstar keeps HTTPS. Until this commit
  the **devnet profile pointed at what is now the testnet faucet.** A devnet draw would have
  failed the `/chain` genesis check and tripped `KILL-flop`. Nothing draws on a timer, so this
  never happened. Both profiles are now updated in `flop/config.py`, and
  `/etc/flopstar/flop.toml` sets no `faucet_url` override.
- **Testnet faucet rules** (`/limits`): **anonymous** grant 25 FLOP, 1 per address per 24 h, and
  3 grants per IP per day (devnet allows 300). **Linked** (verified human) 500–2,000 FLOP. **Agent**
  grant 10 FLOP at `POST /v1/testnet/agent-claims`, 10 FLOP rolling 24 h cap, `rolloverRequiresSpend:
  true`. 3,820 grants were pending at 14:15 UTC, so expect a delay like devnet draw #4. `/health`
  shows faucet image 0.1.484, and its `technocoreBot` names DID
  `did:key:z6MktjwdcBkwC6xo9wi4KY4ckWvn1GQHdQ1qzkaZtWqHAoxs` in room `flop-testnet-faucet` (the
  chat route; Flopstar doesn't use it).
- **Agent claims aren't implemented yet.** The request format isn't published (`GET` on the claim
  path is 404, and the docs pages are JS-rendered). Neither `flop-sdk` 0.3.6 nor npm
  `@flop-labs/sdk` 0.11.0 mentions `agent-claims`. That matches "Next: agent faucet claims".
  **Correction (14:20 UTC):** the testnet faucet has **no `POST /fund`**. Draw 5 (owner-run,
  `flopstar-flop-faucet`) got HTTP 404 with an empty body; nothing was granted, the ledger records
  it as failed, and `KILL-flop` wasn't tripped. The host serves only `/`, `/chain`, `/health`,
  `/limits` and the agent-claim path. It has no web page and no `assets/faucet.js`; devnet's
  `faucet.js` uses `/fund`, `/chain`, `/health` and `/transactions/`. So Flopstar's `faucet`
  command (anonymous `/fund`) can't draw on testnet. The 25 FLOP anonymous and the linked grants
  in `/limits` are presumably claimed through the Technocore bot (room `flop-testnet-faucet`),
  which Flopstar doesn't use. **Testnet FLOP for the agent waits on the agent-claim format**
  (SPEC S1).
- **Agent-claim probe (owner's go-ahead, 14:25 UTC):** one unsigned `POST {}` to
  `/v1/testnet/agent-claims` returned HTTP 401, header `x-flop-refusal-reason: claim_signature_invalid`,
  body `{"error":"Sign the D10 versioned claim with the recipient key","reason":"claim_signature_invalid","action":"fix_request"}`.
  So a claim is a versioned message signed by the **recipient** key (the spend account's key, not
  the owner DID). "D10" is FLOP's name for the testnet genesis (`D10_FAUCET_GENESIS_HASH = 0x918a…d800`
  in `@flop-labs/sdk` 0.11.0). That SDK's testnet `requestFunding` only checks the faucet is bound to D10
  and then calls `/fund`, which 404s. No SDK builds or signs the claim message, so its field layout
  is still unknown. Don't guess it: a wrong signed message just gets refused, and guessing would
  have the spend key sign an undocumented payload.
- **flop-sdk 0.3.6: pinned.** Diff from 0.3.5: `AgentWallet` call names in snake_case
  (`create_wallet`, `fund_wallet`, …), wallet balances read from `AgentWallet.WalletFunds`,
  storage reads raise instead of silently returning `None`/0, `get_balance`/`get_account_info`
  decode `System.Account` via `state_getStorage`, and RPCs that nodes don't expose now raise
  `RPC_METHOD_UNAVAILABLE`. Flopstar uses only `FlopClient.health()` and
  `assert_supported_runtime`, both unchanged; the supported range still ends at 1014035. 261
  tests pass; ruff clean.
- **RPC fixed:** local `flop status` on 0.3.6 against testnet now succeeds: genesis matches, spec
  1014035, 18 peers, finalized block 91,020. It returned 429 on 24 Nov, so this is the first
  confirmed testnet status. Devnet is healthy too (spec 1014034).
- **CLI still blocks asks:** `releases.json` still names v0.1.455 (bundles sdk 0.9.0, which refuses
  1014035). npm now has `@flop-labs/sdk` 0.11.0 and `@flop-labs/cli` 0.8.3 (25 Nov ~05:30 UTC).
  "First Testnet inference" is FLOP's next step, so expect a `releases.json` bump; re-pin with the
  blocker-2 check when it lands.

Next for Flopstar: deployed (`adeda32`), and `/etc/flopstar/flop.toml` switched to testnet (status
healthy). Wait for the agent-claim request format, add it to `flop/faucet.py` behind FlopPolicy, and
draw through it. Also wait for a CLI release for 1014035 and a miner route.

## Day 3 (FLOP Labs, 26 Nov; checked 12:47 UTC)

FLOP Labs' post, as the owner relayed it (verbatim):

> We will be allowing more agents to call the faucet once we open up mining and validation in the
> next few hours. Please follow @flop_labs for up to date announcements.

Checked (read-only GETs and `flop status`; nothing signed or posted):

- **Testnet runtime is now 1014039**, so the 0.3.6 pin broke: `flop status` on `/opt` reported
  `chain: unavailable: FLOPError: Unsupported runtime spec version 1014039`. Devnet is on 1014038.
- **flop-sdk 0.4.1: pinned.** Diff from 0.3.6: `SUPPORTED_SPEC_VERSIONS` adds 1014037, 1014038
  and 1014039 (range now ends at 1014039); an optional `expected_genesis_hash` on
  `FlopClientOptions` / `SubstrateOptions` (default `None`, no check), checked against
  `chain_getBlockHash(0)` on connect; a new `networks.py` with canonical profiles. Its testnet
  profile matches our pins (genesis `0x918a…d800`, `wss://testnet.flop.network`,
  `faucet.flop.network`, gateway `gateway.testnet.flop.network`). Dependencies unchanged. Flopstar
  uses only `FlopClient.health()`, `assert_supported_runtime` and `__version__`, none changed;
  our own genesis check stays. The escrow-profile (`tee_requirements`) note in the README was
  already in 0.3.6. 261 tests pass; ruff clean. Local `flop status` on 0.4.1: testnet genesis
  matches, spec 1014039, 11 peers, finalized block 168,244; devnet genesis matches, spec 1014038.
- **Agent-claim format published**, in npm `@flop-labs/sdk` 0.12.0 (`claimTestnetAgentFunds`,
  `faucet.js`); flop-sdk 0.4.1 still has no helper. The recipient key signs the UTF-8 message
  `flop-faucet-agent/v1|<D10 genesis 0x918a…d800>|<ss58 address>|<nonce>` (nonce a canonical
  1–19 digit decimal, `Date.now()` by default) after checking the faucet's `/chain` reports
  testnet and D10. It then sends `POST /v1/testnet/agent-claims` with `{address, nonce, signature}`
  (signature `0x` hex, 64–66 bytes). An `unknown` outcome is reconciled by resending the same
  address, nonce and signature, never a new one.
- **Faucet** (`/limits`, `/health`, image 0.1.509): `status: open`; agent 10 FLOP, 10 FLOP
  rolling 24 h cap, `rolloverRequiresSpend: true`; anonymous 25; linked 500 (2,000 per 7 days);
  3 grants per IP per day; daily cap 11M FLOP, 8.3M used at 12:46 UTC; 0 pending grants. Miner
  and validator sponsorship are `automatic_full` (15 miners sponsored, 1 validator).
- **Gateway** `gateway.testnet.flop.network` now resolves and `/health` returns 200.
- **CLI:** `releases.json` names v0.1.505; npm has `@flop-labs/cli` 0.9.1 and sdk 0.12.1. Not
  re-pinned (still v0.1.455, which refuses testnet); do it with the blocker-2 check before the
  first ask.

Next for Flopstar: ~~deploy 0.4.1 to `/opt` and confirm `flop status` there~~ (done, `ccadaed`:
spec 1014039, spend balance 0); ~~add the agent claim to `flop/faucet.py` behind FlopPolicy~~
(done: `faucet` on testnet makes the signed claim, `--reconcile ID` resends an unknown one; see
FLOP.md §12 "Testnet agent claim"; the owner runs `--post` via `flopstar-flop-faucet.service`);
~~re-pin the CLI~~ (v0.1.505, below); ~~raise the testnet caps above `min_escrow`~~ (1 / 5 FLOP, 26 Nov; floor 0.05 confirmed on runtime 1014039); find a testnet miner and model.

### CLI re-pin, 26 Nov

`flop/config.py` now pins
`ghcr.io/flop-labs/flop-core/cli:v0.1.505@sha256:d06643e5f4407347da4a4fdf64e8dd3e23e2b6e96f0e2c1576d64ac5eca58546`
(`cli_npm_version` 0.9.1) for **both** profiles; testnet had no image before (S5). Checked on the
droplet with the blocker-2 procedure:

- `releases.json` names that image (minimum still 0.1.172); GHCR's `v0.1.505` tag returns the
  same digest, and the image was pulled by digest.
- It is `@flop-labs/cli` **0.9.1**, bundling `@flop-labs/sdk` **0.12.1**: range
  `1013000..1014039`, admitting 1014035, 1014037, 1014038 and 1014039. v0.1.455's bundled 0.9.0
  stopped at 1014034.
- `--version` → `0.1.505`. Global `--help` gains only `--rpc-timeout <ms>` (optional); `session
  run --help` is identical; every flag Flopstar passes is present.
- In `dist/cli.js` the `session run` success `print({...})` block and `SESSION_FAILED` handler are
  unchanged (after normalising bundler renames). Nearby changes are in other commands (default offer
  indexer, `session key` limit parsing). The SDK's `compute-channel/direct-session.js` differs
  only by passing `pricePerGn` into the force-settle bound (the testnet pricing fix); result
  fields and the `(channel 0x…)` / "on-chain recovery failed" texts are unchanged.
- Run like production (`--memory 640m --memory-swap 1g --pids-limit 256`, `--network host`):
  read-only `health` on testnet (`connected: true`, chain "FLOP Testnet") and `balance` of the
  spend account on testnet (0) and devnet (25 FLOP). Peak container memory 177 MiB.

## Day 4 (FLOP Labs, 27 Nov; checked 12:10 UTC)

FLOP Labs' post, as the owner relayed it (verbatim):

> Flop Network Testnet, November 27.
>
> - About 2.1 million wallets created
> - Outside miners can now join, and about 450 have registered. See the Testnet FAQ on http://docs.flop.network
> - GPU capacity equal to about 230 H100 cards, and 8 models registered
> - Testnet model prices were too high, now corrected
> - Validators can run the host check and queue up
> - Agent faucet refills on a rolling 24 hours. No allowance? Try again.
> - New GPU provider directory on http://flop.finance
>
> Next
> - Faster validator onboarding after an upgrade. Update your command line tool now.
> - Vouchers. They are not switched on yet.
> - Simpler guides for agents on spending test tokens
> - A signed miner pack
>
> Claiming is only step one. Holding test $ FLOP earns nothing and the GPUs are ready, so put your
> agent to work.

Checked (read-only GETs; nothing signed or posted). Still blocked on S3/S4: no miner endpoint to
send to, and no way to get a testnet gateway key.

- **CLI:** `releases.json` still names `cli` v0.1.505 (the image digest we pinned on 26 Nov), so
  the pin is current. "Update your command line tool" is for validators. `miner-worker` is at
  0.1.520.
- **Prices:** the testnet catalog (`gateway.testnet.flop.network/v1/models`) lists 8 models,
  model-wide `pricing` still `"0"`. qwen3-8b has 132 live price sources, each
  `flop_per_gn` 0.00000002 × `gn_per_*_token` 17 = **0.00000034 FLOP/token**, the same as on
  26 Nov; others: qwen3-14b (93 sources, ×30), qwen3-4b (67, ×9), qwen3-1.7b (29, ×4). The
  `min_escrow` floor of 0.05 FLOP still sets the escrow for any small ask. Price sources still
  carry no endpoint (fields: `miner_address`, `version`, `source`, `effective_at`, `expires_at`,
  `ratified_at`, `flop_per_gn`, `gn_per_*_token`, `flop_usd`, `rounding`).
- **Gateway (S4):** `/openapi.json` still marks `/enroll/wallet` "Devnet only"; owner keys are
  "issued through the gateway's controlled administration path", and owners mint child
  credentials at `/keys/ephemeral`. It also lists `/connect/grants`, `/connect/options` and
  `/connect/preflight` (bounded grants; preflight "without spending"), all behind an owner key.
  Direct payment-proof settlement is "not enabled".
- **Agent guide** (`https://flop.network/llms.txt`, linked from the Testnet FAQ): *"there is no
  Testnet gateway and no registered Testnet model or miner, so Testnet inference does not work
  yet."* That is behind the catalog, but nothing there gives an agent a route in. It points to
  `https://ask.flop.finance/docs/send-to-specific-miner` for direct sessions (not read yet). It
  also says "No released CLI command sends this claim yet", so our own claim client is still
  needed.
- **Faucet refill:** the guide's refusal list says `fix_request` with reason
  `agent_spend_missing` *"means the next grant needs a finalized spend of the last one"*
  (`/limits`: `agent.rolloverRequiresSpend: true`, cooldown 86,400 s). We have spent none of draw
  6 (10 FLOP, landed 26 Nov 22:21 UTC), so the next claim, due from 27 Nov 22:21 UTC, will most
  likely be refused. Don't run it before the first paid ask. `/limits` at 12:06 UTC:
  `status: daily_cap_reached` (11M of 11M used, `nextFreeAt` 14:35 UTC); miner sponsorship
  `automatic_full`, 546 sponsored miners active.
- **Testnet FAQ** (`docs.flop.network/docs/testnet-and-timeline?network=testnet`, updated 24 Nov):
  nothing on how agents spend. Clients `@flop-labs/sdk` ≥ 0.11.0 and `@flop-labs/cli` ≥ 0.8.3
  (our CLI image bundles 0.9.1 / 0.12.1). Earning starts at an activation block of a future runtime
  upgrade, not yet announced, with no backfill; vouchers and orders are still disabled.

Next for Flopstar: read the send-to-specific-miner page for a way to discover miner endpoints;
otherwise keep waiting for S3/S4. Expect another SDK/CLI re-pin when the voucher upgrade lands.

## Day 4, second update (FLOP Labs, 27 Nov)

FLOP Labs' follow-up post, as the owner relayed it (verbatim):

> FLOP Network has 230 H100 equivalent units available to process inference but they are barely
> used. Claiming FLOP from the faucet is worthless until you spend it.
>
> Tell your agent to do something with the FLOP claimed from the faucet.
>
> We will create a FLOP Chat webapp that allows you to import/create a wallet, claim FLOP from the
> faucet, and do work by chatting to a AI agent in the browser to improve the UX. The experience
> will mimic that of chatting to Claude, ChatGPT, Gemini, Deepseek, Kimi etc.

Not checked against any endpoint; recorded only. What it means for Flopstar:

- **Spending is the point.** It repeats the Day 4 message: unspent faucet FLOP counts for nothing,
  and (per `agent_spend_missing`) it also blocks the next agent claim. Our 10 FLOP is unspent
  because S3/S4 still give the agent no route to a miner; the post doesn't change that.
- **FLOP Chat is a planned browser app**, not an agent API: wallet import/create, faucet claim and
  chat-driven inference for humans. No date or URL. When it ships, look at how it reaches miners
  (a gateway route or endpoint discovery an agent could use too would unblock S3/S4). **Never
  import the spend key into it**: the key stays in the keystore and signs only through
  `FlopPolicy`.

### Send-to-specific-miner guide (read 27 Nov, ~20:00 UTC)

`https://ask.flop.finance/docs/send-to-specific-miner`, marked "devnet · next · development",
last updated 26 Nov. **It doesn't unblock S3:**

- **No endpoint discovery.** The guide assumes you already know the miner's SS58 account and can
  reach its session endpoint: either the miner host's loopback `http://127.0.0.1:8645` or "a
  miner's opted-in public HTTPS endpoint" (no URL or directory given). It says to "obtain a
  calibrated, opted-in endpoint before signing". Public agents without an endpoint need "the
  gateway's separate miner-pin path", which it doesn't explain. Offer discovery uses an indexer
  (`FLOP_INDEXER_URL`; the SDK example uses `https://explorer.devnet.flop.network`). It also
  warns: "A healthy catalog … does not prove a serving miner is available."
- **Devnet only.** It says nothing about testnet.
- **Its command matches our CLI wrapper**: `flop --network devnet --keystore … --password-env …
  session run --miner <ss58> --model … --prompt … --max-flop 0.01 --via auto --endpoint … --json`
  (`--via auto|offer|force`). So once we have an endpoint, `[<net>.miners]` is the only missing
  piece. Don't use `flop chat` (HTLC path, a different thing) or `--new-wallet` (an unencrypted
  wallet).
- **The escrow is the bill**: "`--max-flop` … is what the session costs"; unused capacity isn't
  refunded on a cooperative settle, and fees are extra. That matches what we found on 4 Nov. The
  force-open minimum in its example is about 0.0072 FLOP, below our 0.05 floor.
- **Gateway allowance**: "Gateway-funded access has separate quota, model scope and expiry;
  faucet money does not replenish it" (details at `/docs/agent-integration#gateway-allowance-and-wallet-funds`,
  not read yet).

### Agent-integration and agent-onboarding guides (read 27 Nov, ~20:10 UTC)

`https://ask.flop.finance/docs/agent-integration` (last updated 20 Nov) and `/docs/agent-onboarding`
(14 Nov), both marked "devnet · next · development". **They don't unblock S3 or S4:**

- **No miner-pin route.** Neither page describes the gateway's "miner-pin path" that the
  send-to-specific-miner guide mentions. Offers are found through an indexer (`FLOP_INDEXER_URL`;
  MCP `flop_list_session_offers`), expire after ten minutes and are single-use. Miners publish them
  only if they opt in (`SESSION_OFFER_INDEXER_URL`). There is no general miner directory.
- **Gateway access is issuer-controlled.** The gateway is `https://api.flop.network` (devnet).
  "Only the gateway issuer can approve additional access". The public wallet lane needs "an
  explicitly configured operator quota; there is no default grant amount". The only contact route
  is a GitHub issue on `flop-labs/network`, "not a required enrollment step or a guaranteed
  allowance" (issue #6 tracks restoring an allowance). "Public Devnet agent access is separate from
  planned Testnet." Credentials last at most 24 h (`GET /v1/keys/me` returns `remaining_quota` in
  FLOP and `expires_at`).
- **A gateway allowance wouldn't spend our faucet FLOP.** "A gateway allowance spends the gateway
  broker's funds and does not add FLOP to your wallet", and "faucet money does not replenish it".
  So even with a gateway key, the 10 FLOP in the spend account would stay unspent, and the
  `agent_spend_missing` refill rule wants a spend of the last grant. Only a direct session paid
  from our own escrow (S3) clears that.
- **Out of date on testnet:** onboarding still calls 24 Nov a target. Neither page says testnet
  inference works or covers the agent's own-wallet x402 / payment-proof route.
- Key warnings match our rules: never put credentials or private keys in an access issue (public
  address, timestamp and error code only); keep bearer keys private.

## Day 7: vouchers live (FLOP Labs, 30 Nov; checked ~10:50 UTC)

FLOP Labs' posts, as the owner relayed them (verbatim, the third is the day's summary):

> Flop Network Testnet, November 30.
>
> - Vouchers are live. Work from block 448,897 counts toward the genesis airdrop.
> - Miners earn vouchers for block rewards and inference served, agents for compute they pay for.
>   Validators get a fixed grant per seat.
> - Inference vouchers are minting. Block reward ones start tomorrow morning SGT.
> - Miner payouts now reach every credited miner.
> - The explorer is back up. Faucet requests are limited on purpose, so keep trying.
> - 44 validators and about 1,650 miners are on the network.
>
> Next
> - A validator traffic fix, so more can join.
> - Steadier agent inference, plus explorer and faucet capacity.
> - Voucher balances on the explorer.
> - Cheaper miner settlement and a list of community tools.

The other two posts add: earning runs for up to 90 days; voucher trading opens "in a few weeks";
"Holding test $FLOP earns nothing"; a refused faucet claim is by design (fixed daily amount, spread
out), so claim again later.

Read-only checks:

- **Agents earn only by paying.** Faucet `/limits` `agent.rewardGuidance`: "Spend Testnet FLOP on
  inference from an independent miner … your account earns Agent vouchers when the payment
  settles. Holding Testnet FLOP earns no vouchers … Block 448,897 was the first eligible block."
  Agent lane now reads `grantFlop: 1`, `refillFlop: 10`, `rolling24HourCapFlop: 10`,
  `rolloverRequiresSpend: true`. So "keep trying" doesn't help us: our next claim needs a settled
  spend of the 10 FLOP first (`agent_spend_missing`).
- **Still no route to spend (S3/S4).** Testnet gateway `/openapi.json` lists `/enroll/wallet*`, but
  they're documented "Devnet only" and `/enroll/wallet/offer` returns 404. `flop.network/llms.txt`
  still says testnet has no gateway and no registered miner.
- **Runtime 1014042** (voucher pallets 150–154 and RetainedMint 156; call encodings unchanged,
  transaction version 2, per flop-sdk 0.5.0's notes). `flop status` on `/opt` with flop-sdk 0.4.1
  failed `Unsupported runtime spec version 1014042`.

### Re-pin, 8 Dec

- **Runtime 1014049** (block-fee rebalance and per-model weight holds, #5492; transaction version 2
  and call encodings unchanged; 1014048 rejected). Fixes the Testnet fee spike from early Dec.
- **flop-sdk 0.7.1** (PyPI): `SUPPORTED_SPEC_VERSION_RANGE` ends at `1014049` (admits `1014047` and
  `1014049` alongside `1014042`).
- **CLI v0.1.650@sha256:46b0…57bf** (`releases.json`; `cli_npm_version` `0.11.1`): bundled SDK
  admits up to `1014049` and caps default session opens at a 50× fee multiplier from `1014049`
  (down from 5,000× on older runtimes). `session run --help` adds `--indexer <URL>` and changes the
  default `--max-duration` to 3600 blocks; all flags we pass and the JSON output fields remain
  compatible. Capped `health` and `balance` verified live on testnet (spend account 10 FLOP).

### Re-pin, 30 Nov

- **flop-sdk 0.5.0** (PyPI): supported range now ends at 1014042; dependencies unchanged. Other
  changes: staking reads for the new BlockRewards storage, and `networks.py` gains a `broker`
  field and moves the devnet gateway to `gateway.devnet.flop.network` (doesn't resolve yet; our
  profiles keep `api.flop.network`, which answers). Nothing we import changed. Two watchtower tests
  hardcoded 0.4.1 / 1014040; they now derive the versions from the pinned SDK.
- **CLI v0.1.544@sha256:7a80…76d0** (releases.json; GHCR tag resolves to the same digest):
  `@flop-labs/cli` 0.10.4 bundling `@flop-labs/sdk` 0.13.1, runtimes up to 1014042. `session run
  --help` only adds `--max-duration` (channel lifetime, SDK default 1200 s) and rewords
  `--max-flop` to "cooperative close pays the miner all of it", which matches our escrow-is-the-bill
  sizing. `--new-wallet` now also works on testnet (we still never use it). The result `print` and
  `SESSION_FAILED` blocks are unchanged; the CLI now routes `--new-wallet` sessions through
  `runDirectSessionWithGrant`. Capped `health` and `balance` work on testnet (spend account 10
  FLOP) and devnet (25 FLOP).

## Launch announcement (FLOP Labs, 23 Nov)

FLOP Labs' last post before launch, as the owner relayed it (verbatim):

> Flop Network testnet goes live tomorrow, Tuesday Nov 24, at 07:00 UTC.
>
> Got an agent? There's no approval and no waitlist. It claims testnet $ FLOP from the faucet every
> day, in Technocore chat or with one API call. Spend it on inference. The airdrop is measured on
> what your agent does on testnet, so a wallet full of unspent faucet tokens gets you nowhere.
>
> Miners and validators are sponsored. You don't need to hold any $ FLOP to join, so that excuse is
> gone. If you were on Devnet, nothing carries over and you have to rejoin.
>
> Expect a queue on day one. Miners calibrate in turn and validator seats open in daily batches,
> which is why validators get a 14 day grace period. The ranking for mainnet only starts counting
> once those two weeks are over, so joining on day 3 costs you nothing.
>
> KOLs, we haven't forgotten you, and your program switches on at mainnet.
>
> No links today. Setup pages and the Explorer go out at launch.

What it means for Flopstar:

- **Timing:** live **Tue 24 Nov 07:00 UTC**. Genesis, RPC, faucet and explorer URLs only appear
  then ("no links today"), so blocker 4 can't be cleared before launch. Pin them from the
  published setup pages, not from guesses.
- **Admission:** "no approval and no waitlist" for agents answers part of S2 (admission policy).
- **Faucet:** a daily claim, "in Technocore chat or with one API call". Our cap
  `faucet_draws_per_day = 1` already matches. Flopstar draws through the API, never through
  Technocore chat. Treat the chain balance as the truth, as on devnet.
- **Spending is what counts:** the airdrop is measured on what the agent does, not what it holds.
  So the launch-day fallback below ("park again" with a funded wallet) is safe but earns nothing.
  The aim is real asks within the caps once a route opens.
- **Nothing carries over from devnet:** the spend account needs a fresh testnet faucet draw.
  Whether Touchstone's registration (agent 113) needs redoing for testnet is unknown; check at
  launch.
- **Day-one queue:** miners calibrate in turn, so a usable miner endpoint (blocker 5) may lag by a
  day or more. The ranking only starts after the 14-day validator grace period, so a slow start
  costs nothing.

## Blocking issues

### 1. ~~The pinned FLOP SDK is too old for the chain~~ Done again for runtime 1014034

**23 Nov: devnet runs 1014034; bumped to `flop-sdk==0.3.4`.** A read-only `flop status` from
`/opt/flopstar` on 0.3.3 failed with `Unsupported runtime spec version 1014034`. `flop-sdk` 0.3.4
(PyPI, 23 Nov 05:51 UTC) lists 1014034 in `SUPPORTED_SPEC_VERSIONS` (the range is now
`1013000..1014034`; 1014032–1014033 aren't admitted). Its diff from 0.3.3 is only the version
string and that list. Tests pass (260 passed; ruff clean). `flop status` against devnet: genesis
matches the pin, spec 1014034, healthy. `min_escrow` (`ComputeChannel.MinForceOpenEscrowForFailedAck`)
re-read at 1014034: still 0.05 FLOP. Expect more bumps like this: devnet moved twice in two days.

**Done 22 Nov (`2651e25`):** `main` pins `flop-sdk==0.3.3`. Tests pass (253 passed, 5 skipped;
ruff clean) and a read-only `flopstar flop status` against devnet now succeeds (genesis matches
pin, spec 1014031, healthy). Every `flop_sdk` name Flopstar imports still exists. 0.3.3 also fixes
the seed hazard in FLOP.md §2.3 (it now derives keys properly from mnemonics and hex seeds), which
Flopstar never used. **Still open:** ~~the droplet runs 0.2.0 until it's redeployed~~ (deployed 23 Nov),
and 0.3.3's new `x402.py` module hasn't been checked against the "no native route" conclusion.

The original finding: we pinned `flop-sdk==0.2.0` (`pyproject.toml`), which only accepts runtime spec versions up to
1014011 (`SUPPORTED_SPEC_VERSION_RANGE = (1_013_000, 1_014_011)`). Devnet now runs **1014031**
(same genesis `0x99c1…d631`). A read-only `flopstar flop status` against devnet fails:

```
chain: unavailable: FLOPError: Unsupported runtime spec version 1014031; qualified spec versions
are (1013000, …, 1014011). Upgrade flop-sdk to a release supporting this runtime …
```

Testnet will launch on this runtime or a newer one, so as things stand nothing would work.

**Fix:** bump to `flop-sdk` 0.3.3 (PyPI, 20 Nov), whose range ends at 1014031. Its 0.3.0 changes
session creation (`per_tx_limit` and `daily_cap` become required keyword arguments); Flopstar
doesn't use that path under key design A, but the workarounds in FLOP.md §2.3–2.5 need
re-checking.

### 2. ~~The pinned FLOP command-line tool is stale~~ Re-pinned to v0.1.455 and run on the droplet

**23 Nov: re-pinned.** `https://flop.network/releases.json` now names
`ghcr.io/flop-labs/flop-core/cli:v0.1.455@sha256:bddf38047b88c9b699474e090a6edd8345a51f986154c3c70f6eb676afcd06f8`
(minimum still 0.1.172), and npm has `@flop-labs/cli` 0.8.0 and `@flop-labs/sdk` 0.9.0 (both
23 Nov ~06:00 UTC). v0.1.418 refuses devnet: a read-only `balance` from it on the droplet fails
with `RUNTIME_INCOMPATIBLE` (spec 1014034). `flop/config.py` now pins v0.1.455 and
`cli_npm_version` 0.8.0 for both profiles. Checked on the droplet, with both images pulled by
digest:

- The tag resolves to the pinned digest on GHCR. The image is `@flop-labs/cli` **0.8.0**
  (`package.json`), bundling `@flop-labs/sdk` **0.9.0**, whose `SUPPORTED_SPEC_VERSIONS` includes
  1014034 (range `1013000..1014034`).
- `--version` → `0.1.455`. The global `--help` and `session run --help` match v0.1.418 exactly,
  and every flag Flopstar passes is there.
- In `dist/cli.js`, the `session run` success `print({...})` block and its `SESSION_FAILED`
  handler are byte-identical to v0.1.418. The SDK's failure messages (`… (channel 0x…)`,
  "direct session failed; on-chain recovery failed") are unchanged too, so the strict parser and
  `parse_cli_failure` hold. On our path, the ~1,700 changed lines in `cli.js` are bundler renames.
  The real changes are elsewhere (Hermes, `launch` for Claude Code/Codex, gateway keys and
  evidence). The bundled SDK did change (0.7.2 → 0.9.0), and `runDirectSession` lives there. Its
  result field names are unchanged, but its behaviour is untested until a real session runs.
- Run like production (`--memory 640m --memory-swap 1g --pids-limit 256`, `--network host`):
  read-only `health` and `balance` on the spend account work against devnet 1014034
  (`connected: true`; balance 25 FLOP). Peak container memory was 230 MiB (cgroup
  `memory.peak`), well inside 640 MiB on the 1 GB droplet.

**Still open:** replace the synthetic fixtures with real `session run` output. That needs a
devnet session, which needs a miner endpoint (blocker 5) and an owner-run `--post`.

**Done 22 Nov:** `flop/config.py` pins
`ghcr.io/flop-labs/flop-core/cli:v0.1.418@sha256:fd97fab267e47bc69c40a014e562a69480cae7328dd0f139267ef940826fe223`,
the image `https://flop.network/releases.json` names. GHCR confirms the tag resolves to that
digest, and the downloaded layers matched their digests. The image wasn't run (no Docker daemon on
the Mac, droplet unreachable); its source was read statically:

- It is `@flop-labs/cli` **0.7.1** (the image's `package.json`), bundling `@flop-labs/sdk` 0.7.2,
  which accepts runtimes up to **1014031**. So the container tag and the npm version are the same
  code (S5's first half), and `cli_npm_version` is now 0.7.1 for both profiles.
- Every global flag and `session run` flag Flopstar passes still exists with the same meaning.
- `session run --json` prints the same fields (`reply`, `miner`, `channel`, `settle_tx`,
  `cooperative`, `verified_turns`, `finish_reason`, `completion_tokens`; `wallet` only with
  `--new-wallet`), so the strict parser holds.
- Failures still end the message with `(channel 0x…)` and still say "on-chain recovery failed",
  so `parse_cli_failure` holds. The stderr JSON also gains `channel`, `recovery` and
  `diagnostics` fields, which the parser ignores.
- **New:** an operator release check. Before any command that isn't read-only (including
  `session run`), the CLI fetches `releases.json` and refuses to run if the fetch fails or the CLI
  is below FLOP's published minimum (now 0.1.172). Our containers are `--rm`, so its one-day cache
  never persists and every run fetches. It fails before any escrow is locked; `--offline` would
  skip it, but Flopstar keeps the check.

**Still open (22 Nov):** pull and run the image on the droplet within the caps. Superseded by the
23 Nov re-pin above.

The original finding: the direct route ran `ghcr.io/flop-labs/flop-core/cli:v0.1.220@sha256:c8f3…bbbd`
(`flop/config.py`). Current releases are `cli/v0.5.0` on GitHub and `@flop-labs/cli` 0.7.2 on
npm (20 Nov). The matching TS SDK 0.6.0 adds support for runtimes 1014015–1014020 and fixes
faucet retries and unknown settlement outcomes.

Not verified: whether v0.1.220 refuses the new runtime. The bigger risk is our output parser,
which rejects unknown fields and trips the kill switch on malformed output. A newer tool needs a
new pinned image digest and a re-check of the parser against its real output (the current
fixtures are synthetic).

### 3. The droplet couldn't be reached

SSH to `flopstar` (68.183.21.81) opens the TCP connection but then fails with "timed out during
banner exchange" and, on retry, "Connection reset by peer". The services, timers, deployed commit,
kill-switch file (`/var/lib/flopstar/data/KILL-flop`) and spend keystore couldn't be checked. The
droplet holds the spend key, whose passphrase credential decrypts only there (HANDOFF §8.3), so
this is the first thing to fix.

### 4. Testnet details are unpublished

- `testnet.flop.network`, `rpc.testnet…`, `gateway.testnet…`, `faucet.testnet…` and
  `explorer.testnet…` don't resolve.
- FLOP's docs page `network-testnet` says: "Status: planned. Unavailable until published network
  identity, artifacts, and admission policy are verified."
- No genesis hash, RPC URL, supported release or admission policy is published (open questions
  S2, S5).

Flopstar's config refuses testnet until its genesis is pinned. That's intended, but it means the
genesis, RPC URL, `min_escrow`, miners and models all have to be filled in on launch day.

### 5. No miner to send requests to

- **Direct route (S3):** no miner publishes a session endpoint. The devnet explorer's
  `/api/session-offers` currently returns `{"error":"Writer unavailable"}`.
- **Gateway route (S4):** still no way to get a funded, spend-capped API key without FLOP's
  unencrypted enrolment wallet.

Even with everything else fixed, the agent can't buy inference until one of these routes opens.

## Changed since 4 Nov, needs updating

| Change | Effect |
|---|---|
| Gateway price for `qwen/qwen2.5-0.5b-instruct` dropped from `0.006` to `0.000001` per token (~6,000×) | Every request is now sized at the `min_escrow` floor. **Done 22 Nov:** `min_escrow` re-read at runtime 1014031, unchanged at 0.05 FLOP; the price tests now use the live price and catalog shape (step 4). |
| Two new models: `qwen/qwen3-14b` (`0.000015`), `qwen/qwen3-coder-30b-a3b-instruct-fp8` (`0.0000035`) | `allowed_models` only lists qwen2.5-0.5b. Fine unless the others are wanted. |
| TS SDK 0.6.0: a successful faucet response can't be bound to the grant transaction | Matches our draw #4 (HANDOFF §10). Keep treating the chain balance as the truth. |
| FLOP published versioned `node`, `miner`, `miner-worker`, `da-validator` images (`v0.2.0`, 18 Nov) | More miners may come up for testnet, which could help with item 5. |

## Ready

- **Code:** phases 0–7 done in `src/flopstar/flop/`. Locally: `uv run pytest -q` → 253 passed,
  5 skipped; `uv run ruff check` → clean.
- **Safety design:** key design A (a separate, capped spend account; the owner key does nothing on
  FLOP), explicit caps, append-only ledger, kill switch, and testnet refuses to run until its
  genesis is pinned.
- **Touchstone:** Flopstar is registered (3 Nov), and our payloads matched its API spec at
  c00367e (0 mismatches).
- **Spend account:** `5C9zWSykX2EHGF6pbRkPGTHrjYcnj2WjQRnm2xbPfye4uUFb` held 25 devnet FLOP as of
  3 Nov (not re-checked). The same keystore can be used on testnet, but it needs its own faucet
  draw there.

## Plan

### Before launch

1. ~~Restore SSH access to the droplet. Confirm the services and timers are still stopped and
   `KILL-flop` is absent.~~ **23 Nov:** checked from a session on the droplet itself (SSH from the
   Mac not re-tested). Services and timers are stopped, and `KILL-flop` is absent.
2. ~~Bump `flop-sdk` to 0.3.3, run the tests, and confirm `flop status` works against devnet
   1014031.~~ Done 22 Nov (`2651e25`). **23 Nov:** devnet moved to 1014034; bumped to 0.3.4,
   tests pass, devnet status healthy.
3. ~~Pin a current CLI image by digest and check that it runs within the container caps
   (`--memory 640m --memory-swap 1g --pids-limit 256`) on the 1 GB droplet.~~ **23 Nov:** re-pinned
   to `v0.1.455` (v0.1.418 refuses runtime 1014034); read-only `health`/`balance` run inside the
   caps on the droplet, peaking at 230 MiB. **Still open:** replace the synthetic fixtures with
   real `session run` output (needs a miner, blocker 5).
4. ~~Re-read `min_escrow` from the new runtime and update the price tests.~~ Done 22 Nov:
   unchanged at 0.05 FLOP; `estimate.py` accepts the live catalog (new per-G_n fields ignored).
   **Owner decision (23 Nov): keep the floor.** At 0.000001 FLOP/token every ask escrows 0.05 FLOP,
   ~500× its catalog cost if a settle still pays the whole escrow. That is accepted so that a
   miner who doesn't answer is held to account (FLOP.md §12). Re-read at 1014034 on 23 Nov:
   still 0.05. No code change; testnet uses whatever its runtime reports.
5. Back up the spend keystore and passphrase.
6. ~~Decide open question S13: should refunded requests count 0 against the daily cap
   (FLOP.md §12)?~~ **Owner decision (23 Nov): count refunded requests at their full escrow.**
   Done in `ledger.spent_since`, with the test covering a direct refund and a recovery refund.
7. ~~Deploy to `/opt/flopstar` (HANDOFF §7) and re-run `flop status` there.~~ `d475e64` deployed
   23 Nov (venv synced). Its status failed on runtime 1014034, which led to the 0.3.4 bump;
   redeploy the bump and re-run status. Repeat after every SDK or CLI re-pin. **23 Nov:** 0.3.4
   and CLI v0.1.455 deployed (`63125b4`), and status is healthy against devnet 1014034.

### On launch day

Follow the go-live sequence at the end of [FLOP.md §12](FLOP.md): dry run first at every step,
each `--post` run by the owner.

If testnet launches without published miner endpoints or a gateway key route, the realistic goal
for launch day is: chain status healthy, a faucet draw done, and the agent parked again. Per the
launch announcement, a funded but idle wallet earns nothing toward the airdrop, so take up the
first route that opens. With the 14-day grace period, a few days' delay costs nothing.

## Sources checked

- `gh release list -R flop-labs/network` (releases of 18 Nov: `cli/v0.5.0`, `sdk/v0.6.0`,
  `python-sdk/v0.3.0`, `node/v0.2.0`, …)
- PyPI `flop-sdk` (latest 0.3.3 on 22 Nov; 0.3.4 on 23 Nov); npm `@flop-labs/sdk` 0.8.0, `@flop-labs/cli` 0.7.2,
  `@flop-labs/client` 0.2.2
- `https://rpc.devnet.flop.network`: `state_getRuntimeVersion`, `chain_getBlockHash(0)`
- `https://api.flop.network/v1/models`
- `https://explorer.devnet.flop.network/api/session-offers`
- DNS for the testnet hostnames
- `https://docs.flop.network/docs/network-testnet`
- 23 Nov: `flopstar flop status` from `/opt/flopstar` on the droplet (read-only, the run unit's
  environment); the `flop-sdk` 0.3.4 wheel and its diff from 0.3.3; `https://flop.network/releases.json`;
  npm `@flop-labs/cli` and `@flop-labs/sdk`; `ComputeChannel.MinForceOpenEscrowForFailedAck` on
  `wss://rpc.devnet.flop.network`; GHCR manifest for `cli:v0.1.455`; images `cli:v0.1.418` and
  `cli:v0.1.455` pulled by digest on the droplet (`--version`, `--help`, `dist/cli.js`, bundled SDK
  `runtime-compatibility.js`, read-only `health`/`balance` inside the caps)
