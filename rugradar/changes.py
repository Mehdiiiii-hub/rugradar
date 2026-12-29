"""Compare two scans of the same token: what moved between them?

A single scan is a photograph. Most scams are visible in the second one.
"""

from dataclasses import dataclass

from rugradar.models import Evidence

MIN_MOVE = 0.02  # ignore changes smaller than two points


@dataclass
class Change:
    direction: str  # worse, better, neutral
    text: str


def compare(old: Evidence, new: Evidence) -> list[Change]:
    if old.mint != new.mint:
        raise ValueError("these cases are about two different tokens")
    if old.scanned_at > new.scanned_at:
        old, new = new, old
    found = [*_controls(old, new), *_liquidity(old, new), *_positions(old, new)]
    order = ["worse", "better", "neutral"]
    return sorted(found, key=lambda c: order.index(c.direction))


def _controls(old: Evidence, new: Evidence):
    if new.supply > old.supply:
        yield Change("worse", f"{(new.supply - old.supply) / old.supply:.1%} more tokens were created")
    for key, before, after in (("mint", old.mint_authority, new.mint_authority),
                               ("freeze", old.freeze_authority, new.freeze_authority)):
        if before and not after:
            yield Change("better", f"the {key} key was given up")
        elif before and after and before != after:
            yield Change("neutral", f"the {key} key moved to another address")
    before, after = (sum(h.frozen for h in ev.holders) for ev in (old, new))
    if after > before:
        yield Change("worse", f"{after - before} more top holders are frozen")


def _liquidity(old: Evidence, new: Evidence):
    # The same yardstick for both: what counts as money may be better known the second time.
    money = {p.quote for ev in (old, new) for p in ev.pools if p.real_money}
    before, after = (sum(p.liquidity_usd or 0 for p in ev.pools if p.quote in money)
                     for ev in (old, new))
    if before and abs(move := after / before - 1) >= 0.10:
        yield Change("worse" if move < 0 else "neutral",
                     f"liquidity went from ${before:,.0f} to ${after:,.0f} ({move:+.0%})")
    if old.lp and new.lp and new.lp.total < old.lp.total * (1 - 5 * MIN_MOVE):
        yield Change("worse", f"{1 - new.lp.total / old.lp.total:.0%} of the liquidity tokens were "
                              "exchanged for the money in the pool")
    elif old.lp and new.lp:
        before, after = old.lp.share("wallet"), new.lp.share("wallet")
        if abs(after - before) >= MIN_MOVE:
            yield Change("worse" if after > before else "better",
                         f"liquidity in the hands of wallets went from {before:.0%} to {after:.0%}")


def _positions(old: Evidence, new: Evidence):
    if old.launch and new.launch:
        for who, before, after in (
            ("the creator", old.launch.creator_holds or 0, new.launch.creator_holds or 0),
            ("the launch wallets", *(sum(i.holds for i in ev.launch.insiders) for ev in (old, new))),
        ):
            if old.share(before) - new.share(after) >= MIN_MOVE:
                yield Change("worse", f"{who} went from {old.share(before):.1%} to "
                                      f"{new.share(after):.1%} of the supply")
    if old.holders and new.holders:
        before, after = (sum(ev.share(h.amount) for h in
                             [h for h in ev.holders if h.kind == "wallet"][:10]) for ev in (old, new))
        if abs(after - before) >= MIN_MOVE:
            yield Change("worse" if after > before else "better",
                         f"the ten largest wallets went from {before:.1%} to {after:.1%} of the supply")
