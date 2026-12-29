"""Deterministic rules engine: evidence in, findings out.

No network, no AI, no randomness: the same case always gives the same verdict.
The thresholds below are judgement calls, not laws of nature. They are grouped here
so they can be read, argued about and changed.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from rugradar.collect import CHECKS
from rugradar.models import (
    CONFIRMED,
    LIKELY,
    SEVERITY_ORDER,
    TO_VERIFY,
    Evidence,
    Finding,
    Insider,
)
from rugradar.names import copied_token
from rugradar.programs import KNOWN_ISSUERS, KNOWN_TOKENS
from rugradar.traps import TRAPS

# (High from, Medium from), as a share of the total supply
TOP_WALLET = (0.20, 0.10)
TOP_TEN_WALLETS = (0.60, 0.35)
LAUNCH_BLOCK = (0.20, 0.05)
CREATOR_SHARE = (0.10, 0.05)
UNKNOWN_PROGRAM = 0.10

SHARED_FUNDER_WALLETS = 3             # strangers rarely share a private funder three at a time
LAUNCH_GRAB = (0.20, 0.05)            # Critical from, High from: supply taken by one person
CASHED_OUT = 0.50                     # share of a position that is gone
CREATOR_POSITION = 0.01               # below this, a creator had nothing to sell

LP_CRITICAL, LP_MEDIUM = 0.50, 0.05   # share of the pool that wallets can withdraw
THIN_LIQUIDITY = (1_000, 10_000)      # USD: High below, Medium below
HEAVY_FEE_BPS = 1_000                 # 10%
YOUNG_MARKET_HOURS = 24
FICTION_RATIO, FICTION_MIN_CAP, FICTION_MAX_DAYS = 50, 100_000, 30
HONEYPOT_MIN_BUYS, HONEYPOT_SELL_RATIO = 50, 0.02

# Token-2022 options that give nobody power over a holder's tokens.
HARMLESS_EXTENSIONS = {
    "metadataPointer", "tokenMetadata", "groupPointer", "groupMemberPointer", "tokenGroup",
    "tokenGroupMember", "mintCloseAuthority", "interestBearingConfig", "scaledUiAmountConfig",
}


@dataclass
class Verdict:
    level: str    # CRITICAL, HIGH, MEDIUM, INCONCLUSIVE, NO TRAP FOUND
    reason: str


def analyze(ev: Evidence) -> list[Finding]:
    """Run every rule and return the findings, most severe first."""
    findings = list(_control(ev))
    if ev.mint in KNOWN_ISSUERS:
        for f in findings:
            f.severity = "Info"
            f.evidence += f". Expected here: issued by {KNOWN_ISSUERS[ev.mint]}"
    findings += [*_identity(ev), *_holders(ev), *_liquidity(ev), *_launch(ev)]
    catalogue = list(TRAPS)
    return sorted(findings, key=lambda f: (SEVERITY_ORDER.index(f.severity),
                                           catalogue.index(f.trap_id)))


def verdict(ev: Evidence, findings: list[Finding]) -> Verdict:
    """The worst finding decides. Averages would let good news hide a trap."""
    worst = findings[0].severity if findings else "Info"
    if worst in ("Critical", "High"):
        return Verdict(worst.upper(), findings[0].title)
    if ev.unanswered:
        names = ", ".join(CHECKS[key].lower() for key in ev.unanswered)
        return Verdict("INCONCLUSIVE", f"no answer for: {names}. Missing data is not good news")
    if worst == "Medium":
        return Verdict("MEDIUM", findings[0].title)
    return Verdict("NO TRAP FOUND", "none of the known traps matched. This does not mean safe")


def severity_counts(findings: list[Finding]) -> dict[str, int]:
    return {level: sum(f.severity == level for f in findings) for level in SEVERITY_ORDER}


# --- Token controls ---------------------------------------------------------

def _control(ev: Evidence) -> Iterator[Finding]:
    if ev.mint_authority:
        yield _finding("TKN-01", "Critical", f"mintAuthority = {ev.mint_authority}")

    frozen = [h for h in ev.holders if h.frozen]
    if frozen:
        yield _finding("TKN-02", "Critical",
                       f"{len(frozen)} of the {len(ev.holders)} top holders are frozen right now")
    elif ev.freeze_authority:
        yield _finding("TKN-02", "High", f"freezeAuthority = {ev.freeze_authority}")

    for ext in ev.extensions:
        yield from _extension(ext["extension"], ext.get("state") or {})


def _extension(name: str, state: dict) -> Iterator[Finding]:
    if name in HARMLESS_EXTENSIONS:
        return

    if name == "permanentDelegate":
        if state.get("delegate"):
            yield _finding("TKN-03", "Critical", f"permanentDelegate = {state['delegate']}")

    elif name == "defaultAccountState":
        if state.get("accountState") == "frozen":
            yield _finding("TKN-04", "Critical", "defaultAccountState = frozen")

    elif name == "transferFeeConfig":
        old = state["olderTransferFee"]["transferFeeBasisPoints"]
        new = state["newerTransferFee"]["transferFeeBasisPoints"]
        rate = f"{new / 100:g}%" if old == new else f"{old / 100:g}% then {new / 100:g}%"
        authority = state.get("transferFeeConfigAuthority")
        control = f"can be changed by {authority}" if authority else "cannot be changed"
        if old or new or authority:
            yield _finding("TKN-05", "High" if max(old, new) >= HEAVY_FEE_BPS else "Medium",
                           f"transfer fee {rate}, {control}")

    elif name == "transferHook":
        if state.get("programId"):
            yield _finding("TKN-06", "High", f"hook program = {state['programId']}", TO_VERIFY)
        elif state.get("authority"):
            yield _finding("TKN-06", "Medium",
                           f"no hook today, {state['authority']} can add one")

    elif name == "pausableConfig":
        if state.get("paused"):
            yield _finding("TKN-07", "Critical", "the token is paused right now")
        elif state.get("authority"):
            yield _finding("TKN-07", "High", f"pause authority = {state['authority']}")

    elif name == "nonTransferable":
        yield _finding("TKN-08", "Critical", "nonTransferable is set")

    else:
        yield _finding("TKN-09", "Medium", f"extension '{name}' is not reviewed", TO_VERIFY)


# --- Identity ---------------------------------------------------------------

def _identity(ev: Evidence) -> Iterator[Finding]:
    # The evidence never repeats the raw name: it is written by the creator, and
    # this text is later given to the language model.
    if copied := copied_token(ev.mint, ev.symbol, ev.name):
        symbol, real_mint = copied
        yield _finding("NAM-01", "High", f"reads as {symbol}, whose real address is {real_mint}")
    if ev.name_tricks:
        yield _finding("NAM-02", "Medium", f"the name contains {' and '.join(ev.name_tricks)}")


    # A copied original is not to blame: only speak when another one was there first, or is bigger.
    born = min((p.created_at for p in ev.pools if p.created_at), default=None)
    older = [n for n in ev.namesakes if born and n.created_at and n.created_at < born]
    bigger = [n for n in ev.namesakes if n.liquidity_usd > ev.liquidity_usd]
    if (older or bigger) and ev.mint not in KNOWN_TOKENS:
        count = len(ev.namesakes)
        yield _finding("NAM-03", "Medium",
                       f"at least {count} other Solana token{'s' * (count != 1)} with the same name: "
                       f"{len(older)} older, {len(bigger)} with more liquidity. The most liquid is "
                       f"{ev.namesakes[0].mint}", CONFIRMED)


# --- Holders ----------------------------------------------------------------

def _holders(ev: Evidence) -> Iterator[Finding]:
    wallets = [h for h in ev.holders if h.kind == "wallet"]
    if wallets:
        top = ev.share(wallets[0].amount)
        if level := _level(top, TOP_WALLET):
            yield _finding("HLD-01", level, f"{wallets[0].owner} holds {top:.1%} of the supply",
                           TO_VERIFY)
        ten = ev.share(sum(h.amount for h in wallets[:10]))
        if len(wallets) > 1 and (level := _level(ten, TOP_TEN_WALLETS)):
            yield _finding("HLD-02", level,
                           f"the {min(10, len(wallets))} largest wallets hold {ten:.1%} of the supply",
                           LIKELY)

    for h in ev.holders:
        if h.kind == "program" and ev.share(h.amount) >= UNKNOWN_PROGRAM:
            yield _finding("HLD-03", "Medium",
                           f"{h.owner} holds {ev.share(h.amount):.1%} of the supply", TO_VERIFY)


# --- Liquidity --------------------------------------------------------------

def _liquidity(ev: Evidence) -> Iterator[Finding]:
    if ev.lp and ev.lp.total:
        yield from _lp_ownership(ev)
    if ev.checks.get("market") != "ok":
        return
    if not ev.pools:
        yield _finding("LIQ-04", "High", "no trading pair found")
        return

    on_curve = ev.checks.get("lp", "").startswith("not applicable: still on the pump.fun curve")
    usd = ev.liquidity_usd
    if not on_curve and usd < THIN_LIQUIDITY[1]:
        yield _finding("LIQ-02", "High" if usd < THIN_LIQUIDITY[0] else "Medium",
                       f"${usd:,.0f} of liquidity against SOL, USDC, USDT or a token as solid", CONFIRMED)

    buys = sum(p.buys_24h for p in ev.pools)
    sells = sum(p.sells_24h for p in ev.pools)
    if buys >= HONEYPOT_MIN_BUYS and sells <= buys * HONEYPOT_SELL_RATIO:
        yield _finding("LIQ-03", "High", f"{buys} buys but only {sells} sells in 24 hours", LIKELY)

    created = [p.created_at for p in ev.pools if p.created_at]
    if created:
        hours = (ev.scanned_at - min(created)) / 3600
        if hours < YOUNG_MARKET_HOURS:
            yield _finding("LIQ-05", "Medium", f"oldest pool is {hours:.1f} hours old")

        cap = ev.market_cap
        if (not on_curve and usd and hours < FICTION_MAX_DAYS * 24
                and cap >= FICTION_MIN_CAP and cap / usd >= FICTION_RATIO):
            yield _finding("LIQ-06", "Medium",
                           f"${cap:,.0f} of market cap on ${usd:,.0f} of liquidity", CONFIRMED)


def _lp_ownership(ev: Evidence) -> Iterator[Finding]:
    lp = ev.lp
    in_wallets = lp.share("wallet")
    # What the 20 largest accounts do not explain is reported, not ignored.
    other = max(0.0, 1 - in_wallets - lp.share("burned", "locked"))
    detail = (f"{lp.pool_type}: {lp.share('burned'):.1%} burned, {lp.share('locked'):.1%} locked, "
              f"{in_wallets:.1%} in wallets")
    wallets = [h for h in lp.holders if h.kind == "wallet"]
    if wallets and in_wallets >= LP_MEDIUM:
        creator = ev.launch.creator if ev.launch else None
        who = "the token creator" if wallets[0].owner == creator else wallets[0].owner
        yield _finding("LIQ-01", "Critical" if in_wallets >= LP_CRITICAL else "Medium",
                       f"{detail}. Largest: {who}")
    elif other >= LP_MEDIUM:
        yield _finding("LIQ-01", "Medium", f"{detail}, {other:.1%} held elsewhere", TO_VERIFY)


# --- Launch -----------------------------------------------------------------

def _launch(ev: Evidence) -> Iterator[Finding]:
    if not ev.launch:
        return
    launch = ev.launch
    early = ev.share(sum(launch.buyers.values()))
    if level := _level(early, LAUNCH_BLOCK):
        yield _finding("LCH-01", level,
                       f"{_wallets(len(launch.buyers))} other than the creator took {early:.1%} of "
                       f"the supply in slot {launch.slot}", LIKELY)
    holds = ev.share(launch.creator_holds or 0)
    if level := _level(holds, CREATOR_SHARE):
        yield _finding("LCH-02", level,
                       f"creator bought {ev.share(launch.creator_bought):.1%} at launch, "
                       f"holds {holds:.1%} now")
    if (ev.share(launch.creator_bought) >= CREATOR_POSITION and launch.creator_holds is not None
            and launch.creator_holds <= launch.creator_bought * (1 - CASHED_OUT)):
        yield _finding("LCH-05", _grab(ev.share(launch.creator_bought)),
                       f"creator bought {ev.share(launch.creator_bought):.1%} at launch, "
                       f"holds {holds:.1%} now")
    yield from _insiders(ev)


def _insiders(ev: Evidence) -> Iterator[Finding]:
    insiders = ev.launch.insiders
    for funder, group in funding_groups(insiders, "new hub").items():
        if len(group) >= SHARED_FUNDER_WALLETS:
            share = ev.share(sum(i.bought for i in group))
            yield _finding("LCH-03", "Medium",
                           f"{len(group)} of {len(insiders)} traced launch wallets got their first SOL "
                           f"from {funder}. It is as busy as an exchange, but it was only "
                           f"{duration(group[0].funder_age or 0)} old at the time. Together they bought "
                           f"{share:.1%} of the supply", TO_VERIFY)
    for funder, group in funding_groups(insiders).items():
        by_creator = group[0].funder_kind == "creator"
        if not by_creator and len(group) < SHARED_FUNDER_WALLETS:
            continue
        share = ev.share(sum(i.bought for i in group))
        severity = _grab(share)
        who = f"the token creator ({funder})" if by_creator else funder
        yield _finding("LCH-03", severity,
                       f"{len(group)} of {len(insiders)} traced launch wallets got their first SOL "
                       f"from {who}. Together they bought {share:.1%} of the supply")

    bought = sum(i.bought for i in insiders)
    gone = sum(max(0, i.bought - i.holds) for i in insiders)
    if bought and ev.share(bought) >= LAUNCH_BLOCK[1] and gone / bought >= CASHED_OUT:
        yield _finding("LCH-04", "High",
                       f"{gone / bought:.0%} of the {ev.share(bought):.1%} bought by "
                       f"{_wallets(len(insiders))} at launch has left their hands", LIKELY)


def funding_groups(insiders: list[Insider],
                   *kinds: str) -> dict[str, list[Insider]]:
    """Launch wallets grouped by the person who funded them, services excluded."""
    groups: dict[str, list[Insider]] = {}
    for insider in insiders:
        if insider.funder_kind in (kinds or ("creator", "wallet")):
            groups.setdefault(insider.funder, []).append(insider)
    return dict(sorted(groups.items(), key=lambda g: -sum(i.bought for i in g[1])))


# --- Helpers ----------------------------------------------------------------

def _level(value: float, thresholds: tuple[float, float]) -> str | None:
    high, medium = thresholds
    return "High" if value >= high else "Medium" if value >= medium else None


def duration(seconds: int) -> str:
    # Each unit starts at two, so none of them is ever singular.
    for size, unit in ((86_400, "days"), (3600, "hours"), (60, "minutes")):
        if seconds >= 2 * size:
            return f"{seconds // size} {unit}"
    return f"{seconds} seconds"


def _grab(share: float) -> str:
    critical, high = LAUNCH_GRAB
    return "Critical" if share >= critical else "High" if share >= high else "Medium"


def _wallets(count: int) -> str:
    return f"{count} wallet" + "s" * (count != 1)


def _finding(trap_id: str, severity: str, evidence: str, confidence: str = CONFIRMED) -> Finding:
    trap = TRAPS[trap_id]
    return Finding(trap_id, trap.title, severity, evidence, confidence, list(trap.aadapt))
