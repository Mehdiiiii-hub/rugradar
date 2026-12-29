# Token Inspection Report

> **Synthetic case.** This token does not exist. It was built to demonstrate the detection.

**Token:** DOTT (Disco Otter)  
**Mint:** `GWYnJuj28JrgDKmP4TTjYqDFXvzDzZWeAaEHni1fihXe`  
**Evidence collected:** 2026-12-28 18:00 UTC  
**Evidence SHA-256:** `95d2c9f179bca20766624081e4c33a363f6a6018610b2f77ee05e151502fdbc0`  
**Verdict:** 🟥 **CRITICAL**: The launch wallets share one source of money

> This report describes how a token is built. It is not investment advice, and no verdict means that a token is safe. The name and symbol are chosen by the creator and prove nothing: only the mint address identifies a token.

## 1. Overview

| Severity | Findings |
|---|---|
| 🟥 Critical | 1 |
| 🟧 High | 1 |
| 🟨 Medium | 2 |
| 🟦 Low | 0 |
| ⬜ Info | 0 |

| Check | Status |
|---|---|
| Token controls | ok |
| Holders | ok |
| Market | ok |
| Liquidity ownership | not applicable: still on the pump.fun curve, no one holds LP tokens |
| Launch block | ok |
| Launch wallets' money | ok |
| Same name elsewhere | ok |

## 2. AI briefing

*Not generated: disabled with --no-ai.*

## 3. Who controls this token

| Address | Type | What it can do |
|---|---|---|
| `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` | wallet | perhaps act through 7 launch wallets it paid for (27.4% of the supply) |

**What is left if they leave.** Computed from the pool, before fees and without new buyers:

| If | Supply sold | Price | Money leaving the pool |
|---|---|---|---|
| The launch wallets and the creator sell | 36.5% | -62% | 85% |
| The 10 largest wallets sell | 36.5% | -62% | 85% |

## 4. Findings

### F-001 · The launch wallets share one source of money

- **Severity:** 🟥 Critical
- **Confidence:** Confirmed on-chain
- **Evidence:** `7 of 9 traced launch wallets got their first SOL from 8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU. Together they bought 27.4% of the supply`
- **MITRE AADAPT (closest match):** [ADT3021.001](https://aadapt.mitre.org/techniques/ADT3021.001/)

**The trick (LCH-03).** One person creates ten wallets, sends SOL to each, and has them all buy at launch. The holder list shows ten strangers, the money shows one owner.

**Limits.** Looks one step back only: a longer chain of transfers escapes it. Addresses that were already as busy as an exchange when they paid are ignored, since they fund strangers.

**Check by hand.** Open the address that paid. How many other wallets did it pay that day, and did they buy the same token?

### F-002 · Bought in the same block as the launch

- **Severity:** 🟧 High
- **Confidence:** Likely
- **Evidence:** `9 wallets other than the creator took 33.4% of the supply in slot 391204118`
- **MITRE AADAPT (closest match):** [ADT3021.001](https://aadapt.mitre.org/techniques/ADT3021.001/)

**The trick (LCH-01).** The creator prepares several wallets that buy in the very slot the token is created, before anyone can know it exists. From outside they look like independent buyers.

**Limits.** Sniper bots of strangers can also land in that slot. It proves an advantage, not who owns the wallets.

**Check by hand.** Open each launch wallet. Does it buy the launch of many unrelated tokens, like a sniper bot, or only this one?

### F-003 · A few wallets hold most of the supply

- **Severity:** 🟨 Medium
- **Confidence:** Likely
- **Evidence:** `the 10 largest wallets hold 36.5% of the supply`
- **MITRE AADAPT (closest match):** [ADT3021.001](https://aadapt.mitre.org/techniques/ADT3021.001/)

**The trick (HLD-02).** A group that bought early sells together on the people who arrived later.

**Limits.** Same limits as HLD-01.

**Check by hand.** Open the ten wallets. Were they created on the same day, paid by the same address, or did they buy in the same minute?

### F-004 · Very recent market

- **Severity:** 🟨 Medium
- **Confidence:** Confirmed on-chain
- **Evidence:** `oldest pool is 0.7 hours old`

**The trick (LIQ-05).** Most of what matters has not happened yet: insiders have not sold, the pool has not been tested.

**Limits.** Every token was new once. This is context, not an accusation.

**Check by hand.** Scan again in an hour, then tomorrow. What moves between two scans says more than the first one.

## 5. Largest holders

| Owner | Type | Share |
|---|---|---|
| `649r3vtgv4HnVghuhcce3UU4PmMQmga3AHGDkqNCM8PK` | pool (pump.fun bonding curve) | 52.00% |
| `65fDXA3KVE8KoCmEpKWjUgdLDy65Qn7DzPVuiUTciA7` | wallet | 4.60% |
| `2GMT8dFQDrCiFJLfeJC6tTrgwqaHhnxecZMZsmCdweac` | wallet | 4.30% |
| `324EPgYJapzqqrrpwN26hbyhJjxeF8rWD7hub2BGEnti` | wallet | 4.10% |
| `9zvmEvgTawdkVukJPXT4DHStKBKZei4YAMLwhvSk6qQW` | wallet | 3.90% |
| `DK8QKR67DpbouyQJUxsAGYhuyMvKkPhpz9hRkMQudE6g` | wallet | 3.70% |
| `7rDFbAMMVfCeT3istMfcs8Cit51udyHqAgpYB5KsaDWV` | wallet | 3.50% |
| `H4waNbtTJKfKokp1YJvf7G9tpBVcBb3aTM1r3mqP4bx9` | wallet | 3.30% |
| `Ae7SW7BL3JZS6jU7vx3o7iPsK3jAVR1K8MWcUe59gKgm` | wallet | 3.10% |
| `FYfF53ZC3NADiPH84HDkHWpJStJRQYT9BQsXWdJCAB5e` | wallet | 3.10% |
| `HzXHcrFtmPDEws3hufMvU26QHEPgBkZbaqDvXyZ9KyUn` | wallet | 2.90% |
| `GQUvrgMMXBhJLaa1yNVpKVg7RV44RsrnJ7TAxyNm8sMf` | wallet | 2.20% |

## 6. Launch wallets

| Wallet | Bought at launch | Holds now | First SOL from |
|---|---|---|---|
| `65fDXA3KVE8KoCmEpKWjUgdLDy65Qn7DzPVuiUTciA7` | 4.60% | 4.60% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `2GMT8dFQDrCiFJLfeJC6tTrgwqaHhnxecZMZsmCdweac` | 4.30% | 4.30% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `324EPgYJapzqqrrpwN26hbyhJjxeF8rWD7hub2BGEnti` | 4.10% | 4.10% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `9zvmEvgTawdkVukJPXT4DHStKBKZei4YAMLwhvSk6qQW` | 3.90% | 3.90% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `DK8QKR67DpbouyQJUxsAGYhuyMvKkPhpz9hRkMQudE6g` | 3.70% | 3.70% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `7rDFbAMMVfCeT3istMfcs8Cit51udyHqAgpYB5KsaDWV` | 3.50% | 3.50% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `H4waNbtTJKfKokp1YJvf7G9tpBVcBb3aTM1r3mqP4bx9` | 3.30% | 3.30% | `8jJz6eycVT6CX5MBpRiSABLdDwR6d59sQZgXhBpss3GU` (wallet) |
| `FYfF53ZC3NADiPH84HDkHWpJStJRQYT9BQsXWdJCAB5e` | 3.10% | 3.10% | `5c2u1jJ5x8dKXJyms4sTG5rejsH2ckVaUmTkPv53CeQd` (service) |
| `HzXHcrFtmPDEws3hufMvU26QHEPgBkZbaqDvXyZ9KyUn` | 2.90% | 2.90% | too much history to be a throwaway wallet |

## 7. Method

1. Public data read from Solana and DexScreener. No wallet, key or signature involved.
2. Findings produced by a deterministic rules engine. The worst finding sets the verdict.
3. A check without an answer prevents a reassuring verdict.
4. The briefing is written by a local LLM, then checked against the evidence.

*RugRadar 2.0.0, by Mehdi Guellaf*
