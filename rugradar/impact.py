"""What is left if they leave: the arithmetic of a rug pull.

A pool is a balance between two sides, tokens and money, whose product stays
constant. Selling `s` tokens into a pool that holds `t` leaves the price at
(t / (t + s))² of what it was and takes s / (t + s) of the money. Fees are
ignored, and so are the buyers who might step in: this is the size of the hole,
not a forecast.
"""

from dataclasses import dataclass, field

from rugradar.models import Evidence


@dataclass
class Scenario:
    key: str
    title: str
    who: list[str] = field(default_factory=list)
    supply: float = 0.0       # share of the supply sold
    price_drop: float = 0.0   # 0.9 means the price loses 90%
    money_out: float = 0.0    # share of the pool's money that leaves
    usd_out: float | None = None

    @property
    def outcome(self) -> str:
        # Taking liquidity out does not move the price, it removes whoever would buy.
        price = f"the price falls {self.price_drop:.0%}, " if self.price_drop else ""
        return f"{price}{self.money_out:.0%} of the pool's money leaves"


def scenarios(ev: Evidence) -> list[Scenario]:
    """Each way out that exists for this token, the most damaging first."""
    found = []
    if ev.lp and ev.lp.total:
        owners = [h for h in ev.lp.holders if h.kind == "wallet"]
        share = ev.lp.share("wallet")
        if share > 0:
            found.append(Scenario("liquidity", "The liquidity is withdrawn", [h.owner for h in owners],
                                  money_out=share, usd_out=_usd(ev, share)))

    if ev.launch:
        group = {i.wallet: i.holds for i in ev.launch.insiders} or dict(ev.launch.buyers)
        if ev.launch.creator_holds:
            group[ev.launch.creator] = ev.launch.creator_holds
        found.append(_sale(ev, "launch", "The launch wallets and the creator sell", group))

    top = [h for h in ev.holders if h.kind == "wallet"][:10]
    found.append(_sale(ev, "top", f"The {len(top)} largest wallets sell",
                       {h.owner: h.amount for h in top}))
    return sorted((s for s in found if s and s.money_out > 0), key=lambda s: -s.money_out)


def _sale(ev: Evidence, key: str, title: str, group: dict[str, int]) -> Scenario | None:
    sold = sum(group.values())
    if not sold:
        return None
    if ev.curve:
        tokens = ev.curve["virtual_tokens"]
        paid = ev.curve["virtual_quote"] * sold / (tokens + sold)
        money_out = min(1.0, paid / ev.curve["real_quote"]) if ev.curve["real_quote"] else 0.0
    elif ev.lp and ev.main_pool and ev.main_pool.base_tokens:
        # Only pools of the constant product kind reach this point: see _LP_LAYOUTS.
        tokens = ev.main_pool.base_tokens * 10 ** ev.decimals
        money_out = sold / (tokens + sold)
    else:
        return None
    return Scenario(key, title, [w for w, amount in group.items() if amount], ev.share(sold),
                    1 - (tokens / (tokens + sold)) ** 2, money_out, _usd(ev, money_out))


def _usd(ev: Evidence, share: float) -> float | None:
    """Half of a pool's displayed liquidity is money, the other half is the token."""
    pool = ev.main_pool
    if ev.curve or not pool or not pool.liquidity_usd:
        return None
    return pool.liquidity_usd / 2 * share
