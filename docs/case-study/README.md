# Case study: two tokens called Souper Inu

On 28 December 2026, two tokens with the same name and the same symbol were launched on
pump.fun, 58 minutes apart. They were not alone. I scanned both the next night, and the second one
again the day after. The evidence files are in this folder, so the scans can be replayed offline:

```bash
python -m rugradar replay docs/case-study/9TeVGzDo.json --no-ai
python -m rugradar replay docs/case-study/4CnWwRXG.json --no-ai
python -m rugradar replay docs/case-study/4CnWwRXG-next-day.json --no-ai
```

![Left, the first token. Right, the second one.](two-rugs.png)

*Left: the first token. Right: the second. Each knot is a slice of the supply. Blue is held by
the pool, brown by the largest wallets, white by everyone else.*

| | First, `9TeV...epump` | Second, `4CnW...bpump` |
|---|---|---|
| Launched (UTC) | 05:29:05 | 06:27:13 |
| Bought by the creator in the launch block | 13.5% | **80.8%** |
| Held by the creator at the time of the scan | 0% | 0% |
| Other launch block buyers | none | 1 wallet, 8.7%, now 0% |
| Purchases in 24 hours | 14,318 | 1,568 |
| Supply held by the main pool | 40% | **93%** |
| Liquidity | $10,800 | $1,302 |
| Liquidity tokens | burned | burned |
| Mint and freeze keys | given up | given up |
| Verdict | HIGH | CRITICAL |

## What a usual checklist would say

Liquidity burned, no mint key, no freeze key. Both tokens pass the three checks that most
buyers know. What happened is only visible in the launch block.

## The name

The first reading was simple: an original, then a copy an hour later. It was wrong. A copy of the
DexScreener search page saved at 05:52 UTC that morning holds 30 pairs, the maximum it returns,
and all of them are called Souper Inu: **18 different tokens on Solana**, 8 on Robinhood Chain and 1 on BSC, created
within 22 minutes. Another one was created in the same second as the "first" token of this
page.

The next day, RugRadar's own search found 19 tokens besides the one it was scanning. Fifteen of
them were not in the first list, and one had been created 11 seconds before the "first" token.
Both lists together make **at least 34 Solana tokens with this name** in 18 hours. There may be no
original at all, only a name that was in the air at that moment. I did not look for what started
it.

This is the lesson for a buyer: searching for that name is a draw between more than thirty addresses.

## What happened

**The first token** had the deepest pool of the 18 when that search was made, about $32,100. Its
creator took 13.5% at the lowest price and holds nothing today. Nineteen hours later, its main
pool was down to about $9,900.

**The second token** came later, 58 minutes after the first. Its creator bought the whole pump.fun
curve in the block that created the token, which opened the next pool in that same block. With
93% of the supply now in that pool, the likely reading is that it was sold there.

## Following the money

One other wallet bought 8.7% in the launch block of the second token. Its first SOL had come
from `9ore...3gfN`, 45 hours earlier. RugRadar first called that address an exchange, because
it was as busy as one. I opened it on Solscan: no name, and 8,136 accounts funded in less than
three days. It was **78 seconds old** when it paid the wallet.

This is where the chain stops talking. It can be a service that rotates its addresses, or one
person running thousands of wallets. Only the owner of that address knows.

## What cannot be concluded

- The two creators are different addresses. That does not prove that they are different people.
- A balance of zero does not prove a sale. The tokens may have been moved.
- The buyer of the 8.7% is not linked to the creator by anything on the chain.
- Nothing here identifies a person, and nothing here should be used to accuse one.

## What it changed in the tool

These two tokens were the first real launches RugRadar ever read, and it was wrong three times:

1. the pool opened in the launch block was counted as the largest insider;
2. a busy address was trusted as an exchange, whatever its age;
3. the first token trades against a tokenised share, so its main pool was ignored.

Each mistake is now a test. The fourth was about the name, and it became a rule: `NAM-03` reports
the other Solana tokens with the same name when one of them is older or bigger. The first two
evidence files were recorded before that rule existed, the next day's file shows it.
