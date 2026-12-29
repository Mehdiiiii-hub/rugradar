"""Shape an analysis for the interface: shares instead of raw amounts, no logic."""

from dataclasses import asdict

from rugradar import case
from rugradar.changes import compare
from rugradar.collect import CHECKS, NOT_RUN
from rugradar.correlation import correlate_by_wallet
from rugradar.impact import scenarios
from rugradar.models import Evidence
from rugradar.rules import analyze, funding_groups, severity_counts, verdict
from rugradar.traps import BY_HAND, TRAPS


def analysis(ev: Evidence, intact: bool = True, previous: Evidence | None = None) -> dict:
    findings = analyze(ev)
    return {
        "mint": ev.mint, "name": ev.name, "symbol": ev.symbol, "synthetic": ev.synthetic,
        "scannedAt": ev.scanned_at, "sha256": case.identity(ev), "intact": intact,
        "verdict": asdict(verdict(ev, findings)),
        "counts": severity_counts(findings),
        "checks": [_check(key, label, ev.checks.get(key)) for key, label in CHECKS.items()],
        "findings": [{
            "id": f"F-{i:03d}", "trap": f.trap_id, "title": f.title, "severity": f.severity,
            "evidence": f.evidence, "confidence": f.confidence, "aadapt": f.aadapt,
            "trick": TRAPS[f.trap_id].trick, "limits": TRAPS[f.trap_id].limits,
            "byHand": BY_HAND[f.trap_id],
            "who": _who(ev, f.trap_id),
        } for i, f in enumerate(findings, start=1)],
        "controllers": [{"address": c.address, "isWallet": c.is_wallet, "powers": c.powers}
                        for c in correlate_by_wallet(ev)[:8]],
        "holders": [{"owner": h.owner, "share": ev.share(h.amount), "kind": h.kind,
                     "label": h.label, "frozen": h.frozen} for h in ev.holders],
        "launch": _launch(ev),
        "exits": [asdict(s) for s in scenarios(ev)],
        "market": {
            "liquidityUsd": ev.liquidity_usd,
            "marketCapUsd": ev.market_cap,
            "pools": len(ev.pools), "onCurve": ev.curve is not None,
        },
        "changes": [asdict(c) for c in compare(previous, ev)] if previous else None,
        "previousAt": previous.scanned_at if previous else None,
    }


def traps() -> list[dict]:
    return [{"id": key, "by_hand": BY_HAND[key], **asdict(trap)} for key, trap in TRAPS.items()]


def _check(key: str, label: str, status: str | None) -> dict:
    kind, _, note = (status or NOT_RUN).partition(": ")
    return {"key": key, "label": label, "note": note,
            "status": {"ok": "ok", "not applicable": "na"}.get(kind, "missing")}


def _launch(ev: Evidence) -> dict | None:
    if not ev.launch:
        return None
    launch = ev.launch
    return {
        "slot": launch.slot, "time": launch.time, "creator": launch.creator,
        "creatorBought": ev.share(launch.creator_bought),
        "creatorHolds": ev.share(launch.creator_holds or 0),
        "buyers": list(launch.buyers),
        "insiders": [{
            "wallet": i.wallet, "bought": ev.share(i.bought), "holds": ev.share(i.holds),
            "funder": i.funder, "funderKind": i.funder_kind, "established": i.established,
            "funderAge": i.funder_age,
        } for i in launch.insiders],
    }


def _who(ev: Evidence, trap_id: str) -> list[str]:
    """The addresses a finding is about, so the interface can point at them."""
    wallets = [h.owner for h in ev.holders if h.kind == "wallet"]
    if trap_id == "TKN-02":
        return [h.owner for h in ev.holders if h.frozen]
    if trap_id == "HLD-01":
        return wallets[:1]
    if trap_id == "HLD-02":
        return wallets[:10]
    if trap_id == "HLD-03":
        return [h.owner for h in ev.holders if h.kind == "program"]
    if trap_id == "LIQ-01":
        return [h.owner for h in ev.holders if h.kind == "pool"]
    if ev.launch and trap_id in ("LCH-01", "LCH-04"):
        return list(ev.launch.buyers)
    if ev.launch and trap_id == "LCH-03":
        groups = funding_groups(ev.launch.insiders, "creator", "wallet", "new hub")
        return [i.wallet for group in groups.values() for i in group]
    if ev.launch and trap_id in ("LCH-02", "LCH-05"):
        return [ev.launch.creator]
    return []
