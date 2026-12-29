"""Per-wallet correlation: who holds which powers over the token.

CyberSOC AI groups failed logins by source IP, because one failure is noise and
many from the same place is an attack. The idea here is the same. A freeze key
alone can be innocent. The same wallet holding the freeze key, the liquidity
and a quarter of the supply is one person with every way out.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from rugradar.models import Evidence
from rugradar.programs import POOL_AUTHORITIES
from rugradar.rules import funding_groups
from rugradar.solana import has_private_key

MIN_SUPPLY, MIN_LP = 0.05, 0.05  # smaller shares are not a power

# Token-2022 option -> (field holding the address, what it allows)
_EXTENSION_POWERS = {
    "permanentDelegate": ("delegate", "take tokens from any wallet"),
    "transferFeeConfig": ("transferFeeConfigAuthority", "change the transfer tax"),
    "transferHook": ("authority", "change the code run on each transfer"),
    "pausableConfig": ("authority", "pause all transfers"),
}


@dataclass
class Controller:
    """One address and everything it can do to the people holding the token."""
    address: str
    powers: list[str] = field(default_factory=list)

    @property
    def is_wallet(self) -> bool:
        return has_private_key(self.address)


def correlate_by_wallet(ev: Evidence) -> list[Controller]:
    """Group powers by address, the most powerful first."""
    powers: dict[str, list[str]] = defaultdict(list)
    if ev.mint_authority:
        powers[ev.mint_authority].append("create new tokens")
    if ev.freeze_authority:
        powers[ev.freeze_authority].append("freeze any holder")
    for ext in ev.extensions:
        key, power = _EXTENSION_POWERS.get(ext["extension"], (None, ""))
        if key and (address := (ext.get("state") or {}).get(key)):
            powers[address].append(power)
    if ev.lp:
        for h in ev.lp.holders:
            share = h.amount / ev.lp.total if ev.lp.total else 0
            if h.kind in ("wallet", "program") and share >= MIN_LP:
                powers[h.owner].append(f"withdraw {share:.1%} of the liquidity")
    for h in ev.holders:
        if h.kind in ("wallet", "program") and ev.share(h.amount) >= MIN_SUPPLY:
            powers[h.owner].append(f"sell {ev.share(h.amount):.1%} of the supply")
    if ev.launch:
        for funder, group in funding_groups(ev.launch.insiders).items():
            held = ev.share(sum(i.holds for i in group))
            if len(group) > 1 and held >= MIN_SUPPLY:
                powers[funder].append(f"perhaps act through {len(group)} launch wallets it paid for "
                                      f"({held:.1%} of the supply)")
    if ev.launch and ev.launch.creator in powers:
        powers[ev.launch.creator].append("created the token")

    found = [Controller(a, p) for a, p in powers.items() if a not in POOL_AUTHORITIES]
    return sorted(found, key=lambda c: len(c.powers), reverse=True)
