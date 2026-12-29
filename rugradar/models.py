"""Data models shared across the pipeline.

Evidence is what was read on-chain, Finding is what the rules concluded from
it. Keeping them apart means a saved case can be replayed offline and gives
the same verdict.
"""

import unicodedata
from dataclasses import asdict, dataclass, field
from typing import ClassVar

from rugradar.programs import TRUSTED_QUOTES

UNKNOWN_FUNDER = "unknown"
SOLID_QUOTE_USD = 250_000  # below this, a quote token is not treated as money

SEVERITY_ORDER = ["Critical", "High", "Medium", "Low", "Info"]

CONFIRMED = "Confirmed on-chain"
LIKELY = "Likely"
TO_VERIFY = "Needs verification"


def clean_label(text: str | None, limit: int = 32) -> str:
    """Make a token name safe to display.

    Names and symbols are written by whoever created the token, so they are
    hostile input: terminal escape codes, right-to-left overrides and
    zero-width characters are removed, along with Markdown and HTML syntax.
    """
    text = unicodedata.normalize("NFKC", text or "")
    kept = "".join(c for c in text if c.isprintable() and c not in "`|<>[]()*_#$~\\")
    return " ".join(kept.split())[:limit]


@dataclass
class Holder:
    """Everything one owner holds, summed over its token accounts."""
    owner: str
    amount: int
    kind: str          # wallet, exchange, pool, locked, burned, program
    label: str = ""
    frozen: bool = False


@dataclass
class Pool:
    """One trading pair as reported by DexScreener."""
    address: str
    dex: str
    quote: str                      # mint of the other token in the pair
    liquidity_usd: float | None = None
    created_at: int | None = None   # Unix time, seconds
    buys_24h: int = 0
    sells_24h: int = 0
    base_tokens: float | None = None  # tokens in the pool, in display units
    market_cap_usd: float | None = None
    # For a quote other than SOL, USDC or USDT: how much of those it can itself be sold for.
    quote_depth_usd: float | None = None

    @property
    def real_money(self) -> bool:
        """Can what this pool pays out be turned into money? A pool quoted in a worthless
        token can display any dollar amount, one quoted in a tokenised share cannot."""
        return self.quote in TRUSTED_QUOTES or (self.quote_depth_usd or 0) >= SOLID_QUOTE_USD


@dataclass
class LpStatus:
    """Who can take the liquidity out of the main pool."""
    pool: str
    pool_type: str
    lp_mint: str = ""
    total: int = 0                  # LP tokens ever backed by the pool
    burned: int = 0
    holders: list[Holder] = field(default_factory=list)

    def share(self, *kinds: str) -> float:
        held = sum(h.amount for h in self.holders if h.kind in kinds)
        if "burned" in kinds:
            held += self.burned
        return held / self.total if self.total else 0.0


@dataclass
class Insider:
    """A wallet that bought in the launch slot, and where its money came from."""
    wallet: str
    bought: int
    holds: int = 0
    funder: str = ""             # who sent it its first SOL, empty if not found
    funder_kind: str = UNKNOWN_FUNDER  # creator, wallet, service, new hub, unknown
    funded_at: int | None = None  # Unix time, seconds
    payment: str = ""            # signature of that first payment
    funder_age: int | None = None  # of a new hub when it paid, in seconds
    established: bool = False     # too much history to be a throwaway wallet


@dataclass
class Launch:
    """What happened in the slot where a pump.fun token was created."""
    slot: int
    creator: str
    creator_bought: int = 0
    creator_holds: int | None = None
    buyers: dict[str, int] = field(default_factory=dict)  # other wallets: net amount
    time: int | None = None      # Unix time of the launch block, seconds
    insiders: list[Insider] = field(default_factory=list)  # the largest buyers, traced


@dataclass
class Namesake:
    """Another Solana token with the same name."""
    mint: str
    created_at: int | None = None  # of its first known pool, Unix time
    liquidity_usd: float = 0.0


@dataclass
class Evidence:
    """Everything read about one token, at one moment."""
    mint: str
    scanned_at: int
    rpc_host: str = ""
    synthetic: bool = False
    name: str = ""
    symbol: str = ""
    program: str = ""
    decimals: int = 0
    supply: int = 0
    mint_authority: str | None = None
    freeze_authority: str | None = None
    extensions: list[dict] = field(default_factory=list)
    name_tricks: list[str] = field(default_factory=list)
    curve: dict | None = None    # pump.fun reserves while the token is on the curve
    holders: list[Holder] = field(default_factory=list)
    pools: list[Pool] = field(default_factory=list)
    lp: LpStatus | None = None
    launch: Launch | None = None
    # Each check ends as "ok", "not applicable: why" or "unanswered: why".
    checks: dict[str, str] = field(default_factory=dict)
    namesakes: list[Namesake] = field(default_factory=list)
    # Fingerprint of the file it was read from. It is not part of the evidence itself.
    file_sha256: ClassVar[str] = ""

    @property
    def unanswered(self) -> dict[str, str]:
        return {name: status.split(": ", 1)[-1] for name, status in self.checks.items()
                if status.startswith("unanswered")}

    @property
    def main_pool(self) -> Pool | None:
        """The deepest pool, real money first."""
        return max(self.pools, default=None, key=lambda p: (p.real_money, p.liquidity_usd or 0))

    @property
    def liquidity_usd(self) -> float:
        return sum(p.liquidity_usd or 0 for p in self.pools if p.real_money)

    @property
    def market_cap(self) -> float:
        """At the price of the deepest pool. A dead curve keeps showing its last price."""
        return (self.main_pool.market_cap_usd if self.main_pool else None) or 0

    def share(self, amount: int) -> float:
        return amount / self.supply if self.supply else 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Evidence":
        data = dict(data)
        data["holders"] = [Holder(**h) for h in data.get("holders", [])]
        data["pools"] = [Pool(**p) for p in data.get("pools", [])]
        if data.get("lp"):
            lp = dict(data["lp"])
            lp["holders"] = [Holder(**h) for h in lp.get("holders", [])]
            data["lp"] = LpStatus(**lp)
        if data.get("launch"):
            launch = dict(data["launch"])
            # The first cases could count the pool itself among the launch buyers.
            pools = {p.address for p in data["pools"]} | {
                h.owner for h in data["holders"] if h.kind == "pool"}
            launch["buyers"] = {w: a for w, a in launch.get("buyers", {}).items() if w not in pools}
            launch["insiders"] = [Insider(**i) for i in launch.get("insiders", [])
                                  if i["wallet"] not in pools]
            data["launch"] = Launch(**launch)
        data["namesakes"] = [Namesake(**n) for n in data.get("namesakes", [])]
        return cls(**data)


@dataclass
class Finding:
    """One conclusion from the rules engine."""
    trap_id: str
    title: str
    severity: str
    evidence: str
    confidence: str
    aadapt: list[str] = field(default_factory=list)
