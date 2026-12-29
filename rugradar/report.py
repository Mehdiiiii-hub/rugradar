"""Render a token inspection report in Markdown."""

from datetime import UTC, datetime
from itertools import count

from rugradar import __version__
from rugradar.ai import Briefing
from rugradar.case import identity
from rugradar.changes import Change
from rugradar.collect import CHECKS, NOT_RUN
from rugradar.correlation import correlate_by_wallet
from rugradar.impact import scenarios
from rugradar.models import SEVERITY_ORDER, Evidence, Finding, Insider
from rugradar.rules import Verdict, duration, severity_counts
from rugradar.traps import BY_HAND, TRAPS

BADGE = {"Critical": "🟥", "High": "🟧", "Medium": "🟨", "Low": "🟦", "Info": "⬜"}
VERDICT_BADGE = {"CRITICAL": "🟥", "HIGH": "🟧", "MEDIUM": "🟨", "INCONCLUSIVE": "⬜",
                 "NO TRAP FOUND": "🟦"}


def render_report(ev: Evidence, findings: list[Finding], result: Verdict,
                  briefing: Briefing | None = None, ai_error: str | None = None,
                  changes: list[Change] | None = None) -> str:
    when = datetime.fromtimestamp(ev.scanned_at, UTC)
    counts = severity_counts(findings)
    out: list[str] = []
    w = out.append
    numbers = count(1)

    def section(title: str) -> None:
        w(f"## {next(numbers)}. {title}")

    w("# Token Inspection Report")
    w("")
    if ev.synthetic:
        w("> **Synthetic case.** This token does not exist. It was built to demonstrate "
          "the detection.")
        w("")
    w(f"**Token:** {ev.symbol or 'no symbol'} ({ev.name or 'no name'})  ")
    w(f"**Mint:** `{ev.mint}`  ")
    w(f"**Evidence collected:** {when:%Y-%m-%d %H:%M} UTC  ")
    w(f"**Evidence SHA-256:** `{identity(ev)}`  ")
    w(f"**Verdict:** {VERDICT_BADGE[result.level]} **{result.level}**: {result.reason}")
    w("")
    w("> This report describes how a token is built. It is not investment advice, and no "
      "verdict means that a token is safe. The name and symbol are chosen by the creator "
      "and prove nothing: only the mint address identifies a token.")
    w("")

    section("Overview")
    w("")
    w("| Severity | Findings |")
    w("|---|---|")
    for level in SEVERITY_ORDER:
        w(f"| {BADGE[level]} {level} | {counts[level]} |")
    w("")
    w("| Check | Status |")
    w("|---|---|")
    for key, label in CHECKS.items():
        w(f"| {label} | {ev.checks.get(key, NOT_RUN)} |")
    w("")

    section("AI briefing")
    w("")
    if briefing:
        w(f"*Written locally by `{briefing.model}` from the findings below. The model never "
          "sees the token name.*")
        w("")
        w(briefing.text)
        w("")
        if briefing.warnings:
            w("> ⚠️ **AI output verification.** Not supported by the evidence:")
            for warning in briefing.warnings:
                w(f"> - {warning}")
        else:
            w("> ✅ **AI output verification:** every finding ID, address, percentage and "
              "dollar amount in this section matches the evidence. The sentences can still be "
              "clumsy or wrong: the findings below are the reference.")
        if briefing.rewritten:
            w(">")
            w("> The first version failed this check, so the model had to write it again.")
    else:
        w(f"*Not generated{': ' + ai_error.rstrip('.') if ai_error else ''}.*")
    w("")

    section("Who controls this token")
    w("")
    controllers = correlate_by_wallet(ev)
    if controllers:
        w("| Address | Type | What it can do |")
        w("|---|---|---|")
        for c in controllers[:8]:
            kind = "wallet" if c.is_wallet else "program or multisig"
            w(f"| `{c.address}` | {kind} | {', '.join(c.powers)} |")
    else:
        w("No address holds a control key, a share of the liquidity or 5% of the supply.")
    w("")

    exits = scenarios(ev)
    if exits:
        w("**What is left if they leave.** Computed from the pool, before fees and without new "
          "buyers:")
        w("")
        w("| If | Supply sold | Price | Money leaving the pool |")
        w("|---|---|---|---|")
        for s in exits:
            usd = f" (${s.usd_out:,.0f})" if s.usd_out else ""
            price = f"-{s.price_drop:.0%}" if s.price_drop else "unchanged, with nobody left to pay it"
            w(f"| {s.title} | {s.supply:.1%} | {price} | {s.money_out:.0%}{usd} |")
        w("")
    if changes:
        w("**Since the previous scan.**")
        w("")
        for c in changes:
            w(f"- {c.direction}: {c.text}")
        w("")

    section("Findings")
    w("")
    if not findings:
        w("None of the known traps matched.")
        w("")
    for i, f in enumerate(findings, start=1):
        trap = TRAPS[f.trap_id]
        w(f"### F-{i:03d} · {f.title}")
        w("")
        w(f"- **Severity:** {BADGE[f.severity]} {f.severity}")
        w(f"- **Confidence:** {f.confidence}")
        w(f"- **Evidence:** `{f.evidence}`")
        if f.aadapt:
            links = ", ".join(f"[{t}](https://aadapt.mitre.org/techniques/{t}/)" for t in f.aadapt)
            w(f"- **MITRE AADAPT (closest match):** {links}")
        w("")
        w(f"**The trick ({f.trap_id}).** {trap.trick}")
        w("")
        w(f"**Limits.** {trap.limits}")
        w("")
        w(f"**Check by hand.** {BY_HAND[f.trap_id]}")
        w("")

    if ev.holders:
        section("Largest holders")
        w("")
        w("| Owner | Type | Share |")
        w("|---|---|---|")
        for h in ev.holders[:12]:
            kind = f"{h.kind} ({h.label})" if h.label else h.kind
            w(f"| `{h.owner}` | {kind}{', frozen' if h.frozen else ''} | {ev.share(h.amount):.2%} |")
        w("")

    if ev.launch and ev.launch.insiders:
        section("Launch wallets")
        w("")
        w("| Wallet | Bought at launch | Holds now | First SOL from |")
        w("|---|---|---|---|")
        for i in ev.launch.insiders:
            source = ("too much history to be a throwaway wallet" if i.established
                      else "not found" if not i.funder
                      else f"`{i.funder}` ({_funder(i)})")
            w(f"| `{i.wallet}` | {ev.share(i.bought):.2%} | {ev.share(i.holds):.2%} | {source} |")
        w("")

    section("Method")
    w("")
    w("1. Public data read from Solana and DexScreener. No wallet, key or signature involved.")
    w("2. Findings produced by a deterministic rules engine. The worst finding sets the verdict.")
    w("3. A check without an answer prevents a reassuring verdict.")
    w("4. The briefing is written by a local LLM, then checked against the evidence.")
    w("")
    w(f"*RugRadar {__version__}, by Mehdi Guellaf*")
    w("")
    return "\n".join(out)


def _funder(insider: Insider) -> str:
    if insider.funder_kind != "new hub":
        return insider.funder_kind
    return f"busy as an exchange, but only {duration(insider.funder_age or 0)} old when it paid"
