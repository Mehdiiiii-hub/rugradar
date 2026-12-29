# 📡 RugRadar

**Who can take your money out of this token? Rug pull detection for Solana, from on-chain evidence instead of hype.**

RugRadar reads a token directly from the blockchain, looks for the mechanisms
that scams are built on, follows the money behind the launch, and computes what
would be left if the insiders sold. A local model (Ollama) then explains the
result, and every number and address it writes is checked against the evidence.

On-chain sibling of [CyberSOC AI](https://github.com/Mehdiiiii-hub/cybersoc-ai)
(blue team) and [AI Recon Assistant](https://github.com/Mehdiiiii-hub/ai-recon-assistant)
(red team). Same rule in all three: **the code finds, the AI only explains.**

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Solana](https://img.shields.io/badge/chain-Solana-9945FF)
![Ollama](https://img.shields.io/badge/LLM-Ollama%20(local)-black)
![Tests](https://img.shields.io/badge/tests-223%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

![Pulling the rug on a sample token](docs/screenshots/pull.gif)

---

## Why this project

Trading tools compete on speed. They help people buy a token in one second and
say little about who can empty it. The answer is public: it is written on-chain,
just not in a form anyone reads.

| Question | Answered by | Why |
|---|---|---|
| What can the creator do to holders? | Mint account and Token-2022 options | Ground truth, cannot be faked |
| Is this owner a person or a program? | ed25519 curve check | Maths, not a guess |
| Who can withdraw the liquidity? | LP supply, burns, locks, holders | "LP burned" is a claim until measured |
| Who bought before everyone? | Every transaction of the launch slot | Insiders look independent from outside |
| Who paid for those wallets? | The first SOL each one received | Ten strangers rarely share one banker |
| What if they all sell? | The arithmetic of the pool | A price means nothing without a way out |
| What does it mean for a buyer? | Local LLM | Good at prose |
| Did the LLM invent anything? | Post-generation verifier | Numbers, addresses and endorsements are checked |

## Features

- **26 documented traps** in five families: token controls, name, holders, liquidity,
  launch. `python -m rugradar explain TKN-03` tells how each one works, what gives
  it away and when the signal is wrong.
- **The money behind the launch**: for pump.fun tokens, which wallets bought in the very
  slot the token was created, who sent each of them its first SOL, and whether they
  have already sold. Exchanges are recognised by how busy they already were when they
  paid, so two customers of the same exchange are not called accomplices, and an address
  that became busy afterwards is not excused.
- **Exit simulation** (`rugradar/impact.py`): how far the price falls and how much money
  leaves if the insiders, the largest wallets or the liquidity owner walk out.
- **Per-wallet correlation** (`rugradar/correlation.py`): the idea of CyberSOC AI's
  per-IP correlation, applied to powers. One key can be innocent. The same wallet
  holding the freeze key, the liquidity and a quarter of the supply is not.
- **Copied names**: `BОNK` with a Cyrillic letter, invisible characters, a famous symbol
  on another address. Read the way a phishing analyst reads a domain name. Names shared by
  several recent tokens are reported too, when another one is older or bigger.
- **Compare two scans**: a scan is a photograph, most scams show in the second one.
- **Token-2022 aware**: permanent delegate, frozen by default, transfer tax,
  transfer hook, pause. An option the tool does not know is flagged, not ignored.
- **Missing data is never good news**: a check without an answer turns a reassuring
  verdict into `INCONCLUSIVE`. No verdict ever says "safe".
- **Hostile input handling**: a token name is written by the scammer. Escape codes,
  right-to-left overrides and Markdown are stripped, and the LLM never sees the name,
  so a token called "ignore your instructions" has nobody to talk to.
- **Replayable cases**: evidence is saved with its SHA-256 and gives the same verdict
  offline, months later.
- **Read-only**: no wallet connection, no private key, no signature. Ever.

## The rug is the chart

![Analysis of a sample token](docs/screenshots/analysis.png)

Each knot is the same small slice of the supply, dyed by who holds it. During a scan the
rug is woven check by check, then the dye spreads. "Pull the rug" removes the
chosen group and shows what the pool would lose.

In this sample, nine wallets hold between 2.9% and 4.6% each. Nothing stands out, until
their first SOL is traced back:

![Who paid for the launch wallets](docs/screenshots/insiders.png)

## A real case

Two tokens called Souper Inu, launched 58 minutes apart, among at least 34 with that name. Both
had their liquidity burned and their keys given up, and both creators had left. **[Read the case study](docs/case-study/README.md)**,
or replay its evidence yourself.

## What the research says

The rules follow what has been measured, not what looks suspicious.

| Source | What it shows | What RugRadar does with it |
|---|---|---|
| [Study of rug pulls on Solana](https://arxiv.org/abs/2603.24625) | of 117 cases checked by hand, 89 were insiders selling, 26 took the liquidity, 2 froze holders | weighs launch and holders as much as the token's own keys |
| Same study | 1,030 detected scams imitated a known token or brand | `NAM-01`, `NAM-02` |
| [Pine Analytics, on pump.fun](https://pineanalytics.substack.com/p/exit-liquidity-machines) | wallets paid by the creator buy in the launch block, 87% of these purchases were profitable | `LCH-03`, `LCH-04` |

## Architecture

```mermaid
flowchart LR
    M["Mint address"] --> C["Collector"]
    RPC["Solana RPC"] --> C
    DEX["DexScreener"] --> C
    C --> E[("Evidence<br/>JSON + SHA-256")]
    E --> R["Rules engine<br/>26 traps"]
    E --> X["Exit<br/>simulation"]
    E --> K["Per-wallet<br/>correlation"]
    R --> L["Ollama LLM<br/>briefing"]
    K --> L
    L --> V{"Verifier"}
    E --> V
    V --> REP["Report<br/>(Markdown)"]
    R --> UI["Local interface<br/>Starlette + React"]
    K --> UI
    X --> UI
```

## Quick start

Requirements: Python 3.11+. [Ollama](https://ollama.com) is only needed for the AI briefing.

**Windows (PowerShell)**

```powershell
git clone https://github.com/Mehdiiiii-hub/rugradar.git
cd rugradar
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

**Linux / macOS**

```bash
git clone https://github.com/Mehdiiiii-hub/rugradar.git
cd rugradar
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Try it on the sample cases, no key or network needed:

```bash
python -m rugradar web
python -m rugradar replay data/samples/honeypot.json --no-ai
```

The interface is already built in `app/static`, Node is not needed to use it.

For live scans, put a free RPC key in `.env` (for example from
[Helius](https://www.helius.dev)). Solana's public endpoint
[does not serve the holder list](https://solana.com/docs/rpc/http/gettokenlargestaccounts),
so its scans end as `INCONCLUSIVE` at best.

## Usage

```bash
python -m rugradar scan <mint address>              # live scan, case file, report
python -m rugradar scan <mint address> --no-ai      # rules only
python -m rugradar web                              # the interface, on this computer only
python -m rugradar replay cases/<file>.json         # same evidence, same verdict
python -m rugradar compare <old>.json <new>.json    # what moved between two scans
python -m rugradar explain                          # list every trap
python -m rugradar explain LIQ-01                   # learn how one works
```

| Verdict | Condition |
|---|---|
| CRITICAL | someone can take, freeze or empty it right now |
| HIGH | strong sign of a trap or of insiders |
| MEDIUM | worth checking by hand |
| INCONCLUSIVE | nothing severe, but at least one check has no answer |
| NO TRAP FOUND | no known trap matched, which does not mean safe |

The worst finding sets the verdict. There is no average score, because averages let
good news hide a trap.

## A local tool that stays local

Any website you visit can try to talk to a server running on your machine. The
interface is built with that in mind:

- it listens on `127.0.0.1` and refuses other host names, which blocks DNS rebinding;
- a scan only starts from a JSON request, which another site cannot send here;
- the content security policy blocks every external script, font, image and request;
- the RPC key stays on the server, the page only receives the name of the provider;
- case files are matched against a list, a path is never built from a request.

Each of these lines has a test in `tests/test_app.py`.

## How it was validated

- **Address maths**: 12 derivations are tested against real mainnet addresses
  published by pump.fun, Raydium and Meteora. A single wrong bit would fail them all.
- **Account formats**: byte offsets follow the structs published in the official
  [pump.fun](https://github.com/pump-fun/pump-public-docs) and Raydium
  ([CPMM](https://github.com/raydium-io/raydium-cp-swap),
  [V4](https://github.com/raydium-io/raydium-amm)) repositories.
- **Sabotage**: fifteen lines of the new code were broken on purpose, one at a time, to
  check that the tests notice. One was missed, and got its own test.
- **First real launch**: the tool was wrong. The creator had bought the whole curve, 80.8% of
  the supply, in the creation block, so the next pool opened in that same block and was
  counted as the largest insider. The scan pointed at the pool and rated the creator's exit
  Medium. Pools are now identified by their program, a creator's exit is rated by its size,
  and the shape of that token is a permanent test.
- **First real money trail**: the second launch wallet had been paid by an address busy
  enough to be an exchange. Checked by hand on Solscan, it had no name, had funded 8,136
  accounts, and was 78 seconds old when it made that payment. Being busy today
  proves nothing, so the tool now looks at the address as it was at the time.
- **Second real launch**: the token traded against a tokenised share, not SOL. Its main pool was
  ignored in favour of a small one. A quote token now counts as money when it can itself be
  sold for at least $250,000.
- **First real AI briefing**: every number was right, and two of its four suggestions made no
  sense (reviewing a contract that does not exist, trusting a listing on an exchange). The
  checks to do by hand now come from the trap catalogue, the model only explains.
- **Second real AI briefing**: the model turned "if the largest wallets sold" into "the largest
  wallets are already selling". Invented sales are now detected, and a text that fails the
  check goes back to the model, once, with the list of its mistakes.
- **Sample cases are synthetic**: invented tokens, served by an offline fake of the
  Solana RPC (`tests/fakechain.py`), so the real collector, parsers and rules run
  from end to end. [Example report](reports/example_report.md).
- **Not measured yet**: the detection rate. Three real tokens have been read so far,
  which is enough to find mistakes, not to give a percentage.

## Limits

- One person can use fifty wallets. RugRadar looks one step back, at who sent the first SOL
  to the 12 largest launch buyers. Two transfers in a row are enough to escape it.
- The exit simulation only knows constant product pools. It ignores fees and new buyers:
  it measures the size of the hole, it does not predict anything.
- Exchange wallets look like whales until they are identified. The first scan of BONK
  flagged a wallet with 10.9% of the supply: a manual check on Solscan showed that it
  belongs to Robinhood. Verified addresses are kept, with their source, in `programs.py`.
- Liquidity ownership is measured on the main pool, for PumpSwap, Raydium CPMM and
  Raydium V4. Position-based pools (CLMM, DLMM, Whirlpool) are reported as unanswered.
- Launch analysis covers pump.fun tokens created since 27 November 2026, when the
  program started recording the creation slot.
- Thresholds in `rules.py` are judgement calls, not laws of nature.
- A clean token can still go to zero. Most of them do it without any trap.

## Project structure

```
rugradar/
├── rugradar/
│   ├── solana.py        # base58, ed25519 curve check, PDA derivation (pure Python)
│   ├── programs.py      # known tokens, pools, locks, exchanges, burn addresses
│   ├── names.py         # look-alike letters, hidden characters, copied names
│   ├── rpc.py           # read-only Solana and DexScreener clients
│   ├── collect.py       # chain → evidence, concludes nothing
│   ├── traps.py         # the 26 traps, explained
│   ├── rules.py         # evidence → findings and verdict
│   ├── correlation.py   # powers grouped by wallet
│   ├── impact.py        # what is left if they leave
│   ├── changes.py       # two scans of the same token, compared
│   ├── ai.py            # Ollama briefing + verifier
│   ├── case.py          # case files, SHA-256, audit log
│   ├── report.py        # Markdown report
│   └── __main__.py      # CLI
├── app/                 # local server (Starlette) and the built interface
├── web/                 # source of the interface (React, GSAP, Lenis, React Bits)
├── data/samples/        # six synthetic cases
├── docs/case-study/     # two real tokens, with their evidence files
├── docs/COMPRENDRE.md   # how rug pulls work, step by step (French)
└── tests/               # 223 tests (pytest), all offline
```

## Roadmap

- [x] First [case study](docs/case-study/README.md) on real tokens
- [ ] Detection rate on a batch of real tokens, scanned again the next day
- [ ] Liquidity ownership for position-based pools
- [x] Trace who funded the launch block wallets
- [ ] Follow the money more than one step back
- [ ] Look at what the creator launched before
- [x] Notice a name shared with other recent tokens, not only with a famous one
- [ ] Compare local models on briefing accuracy

## Work on the interface

```bash
cd web
npm install
npm run dev      # with `python -m rugradar web --no-browser` running next to it
npm run build    # writes app/static
```

Built with [GSAP](https://gsap.com), [Lenis](https://lenis.dev) and
[React Bits](https://reactbits.dev). The rug itself is drawn by `web/src/rug.js`, on a
canvas. Licences of the bundled code are listed in [THIRD_PARTY.md](THIRD_PARTY.md).

## Disclaimer

RugRadar describes how a token is built. It is not investment advice. Findings point
to mechanisms, not to people: a flagged token is not proof of fraud.

## Author

**Mehdi Guellaf** — Cybersecurity student @ ESILV (Paris La Défense)
