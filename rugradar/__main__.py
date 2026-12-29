"""Command-line interface.

    python -m rugradar web                     open the interface
    python -m rugradar scan <mint>
    python -m rugradar replay data/samples/honeypot.json
    python -m rugradar compare old.json new.json
    python -m rugradar explain TKN-03
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

from rugradar import ai, case
from rugradar.changes import compare
from rugradar.collect import CHECKS, NOT_RUN, collect
from rugradar.correlation import correlate_by_wallet
from rugradar.impact import scenarios
from rugradar.models import Evidence
from rugradar.report import render_report
from rugradar.rpc import PUBLIC_RPC, DexScreener, SolanaRPC, SourceError
from rugradar.rules import analyze, verdict
from rugradar.traps import BY_HAND, TRAPS

CASES_DIR, REPORTS_DIR = Path("cases"), Path("reports")


def rpc_from_env() -> SolanaRPC:
    """Read .env again on each call, so a new key works without a restart."""
    url = dotenv_values().get("SOLANA_RPC_URL") or os.getenv("SOLANA_RPC_URL") or ""
    if not url or "YOUR_KEY" in url:  # still the text copied from .env.example
        url = PUBLIC_RPC
    return SolanaRPC(url)


def _present(ev: Evidence, use_ai: bool, out: str | None) -> None:
    findings = analyze(ev)
    result = verdict(ev, findings)

    print(f"\n    {ev.symbol or '?'} ({ev.name or 'no name'}){'  [synthetic case]' * ev.synthetic}")
    print(f"    {ev.mint}\n")
    for key, label in CHECKS.items():
        status = ev.checks.get(key, NOT_RUN)
        mark = "+" if status == "ok" else "?" if status.startswith("unanswered") else " "
        print(f"[{mark}] {label:<22} {status}")
    print()
    for i, f in enumerate(findings, start=1):
        print(f"F-{i:03d}  {f.severity:<8}  {f.trap_id}  {f.title}")
        print(f"                 {f.evidence}  ({f.confidence})")
    for c in correlate_by_wallet(ev):
        if len(c.powers) > 1:
            print(f"\n[!] One address, {len(c.powers)} powers: {c.address}")
            print(f"    can {', '.join(c.powers)}")
    for s in scenarios(ev):
        print(f"\n[>] {s.title}: {s.outcome}")
    print(f"\n[=] {result.level}: {result.reason}\n")

    briefing, error = None, "disabled with --no-ai"
    if use_ai:
        print("[*] Asking the local model for a briefing (this can take a minute)...")
        try:
            briefing, error = ai.brief(ev, findings, result), None
            for warning in briefing.warnings:
                print(f"[!] AI check: {warning}")
        except RuntimeError as exc:
            error = str(exc)
            print(f"[!] AI briefing skipped: {error}")

    path = Path(out) if out else REPORTS_DIR / f"report_{ev.mint[:8]}_{ev.scanned_at}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(ev, findings, result, briefing, error), encoding="utf-8")
    print(f"[+] Report written to {path}")


def _compare(old_path: str, new_path: str) -> None:
    changes = compare(case.load(Path(old_path))[0], case.load(Path(new_path))[0])
    marks = {"worse": "!", "better": "+", "neutral": " "}
    for c in changes:
        print(f"[{marks[c.direction]}] {c.text}")
    if not changes:
        print("[+] Nothing significant moved between these two scans.")


def _explain(trap_id: str | None) -> int:
    if trap_id is None:
        for key, trap in TRAPS.items():
            print(f"{key}  {trap.title}")
        print("\nDetails: python -m rugradar explain TKN-03")
        return 0
    trap = TRAPS.get(trap_id.upper())
    if trap is None:
        print(f"[-] Unknown trap {trap_id}. List them with: python -m rugradar explain", file=sys.stderr)
        return 1
    print(f"{trap_id.upper()}  {trap.title}\n\nThe trick\n  {trap.trick}\n\n"
          f"What RugRadar reads\n  {trap.reads}\n\nLimits\n  {trap.limits}\n\n"
          f"Check by hand\n  {BY_HAND[trap_id.upper()]}")
    if trap.aadapt:
        print(f"\nMITRE AADAPT (closest match)\n  {', '.join(trap.aadapt)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252

    parser = argparse.ArgumentParser(prog="rugradar", description="Rug pull detection for Solana tokens")
    sub = parser.add_subparsers(dest="command", required=True)
    p_scan = sub.add_parser("scan", help="Inspect a token live, save the case and a report")
    p_scan.add_argument("mint", help="Mint address of the token")
    p_replay = sub.add_parser("replay", help="Analyze a saved case again, offline")
    p_replay.add_argument("case")
    for p in (p_scan, p_replay):
        p.add_argument("--no-ai", action="store_true", help="Rules only")
        p.add_argument("--out", help="Report path")
    p_compare = sub.add_parser("compare", help="What moved between two scans of a token")
    p_compare.add_argument("old")
    p_compare.add_argument("new")
    p_web = sub.add_parser("web", help="Open the interface in your browser")
    p_web.add_argument("--port", type=int, default=8765)
    p_web.add_argument("--no-browser", action="store_true")
    p_explain = sub.add_parser("explain", help="Learn how each trap works")
    p_explain.add_argument("trap", nargs="?")
    args = parser.parse_args(argv)

    try:
        if args.command == "explain":
            return _explain(args.trap)
        if args.command == "compare":
            _compare(args.old, args.new)
            return 0
        if args.command == "web":
            from app.main import serve
            serve(args.port, open_browser=not args.no_browser)
            return 0
        if args.command == "scan":
            rpc = rpc_from_env()
            print(f"[*] Reading {args.mint} through {rpc.host}...")
            ev = collect(args.mint, rpc, DexScreener())
            print(f"[+] Case saved to {case.save(ev, CASES_DIR)}")
        else:
            ev, intact = case.load(Path(args.case))
            print("[+] Evidence fingerprint verified." if intact
                  else "[!] The evidence does not match its fingerprint: this file was modified.")
        _present(ev, not args.no_ai, args.out)
    except (SourceError, ValueError, OSError) as exc:
        print(f"[-] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
