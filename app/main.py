"""RugRadar's interface: a local web server, for this computer only.

The pages in app/static are built from web/ (React, GSAP, Lenis). The server
adds what a local tool needs to stay local:

- it listens on 127.0.0.1 and refuses other host names (DNS rebinding);
- scans only start from a JSON POST, which another website cannot send here;
- the content security policy blocks every external script, font and request.
"""

import json
import queue
import threading
import webbrowser
from collections.abc import Iterator
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from app.view import analysis, traps
from rugradar import ai, case
from rugradar.__main__ import rpc_from_env
from rugradar.changes import compare
from rugradar.collect import CHECKS, collect
from rugradar.models import Evidence
from rugradar.report import render_report
from rugradar.rpc import PUBLIC_RPC, DexScreener, SourceError
from rugradar.rules import analyze, verdict

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {"samples": ROOT / "data" / "samples", "cases": ROOT / "cases"}
MAX_UPLOAD = 2_000_000
HEADERS = {
    "Cache-Control": "no-cache",  # ask again each time, or an update could stay invisible
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; "
                               "form-action 'self'; object-src 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class SecurityHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def with_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] += [(k.lower().encode(), v.encode()) for k, v in HEADERS.items()]
            await send(message)
        await self.app(scope, receive, with_headers if scope["type"] == "http" else send)


# --- Case files -------------------------------------------------------------

def read_case(source: str, name: str) -> tuple[Evidence, bool, Evidence | None]:
    """A case and the previous scan of the same token, if there is one."""
    files = {p.name: p for p in FOLDERS.get(source, Path()).glob("*.json")}
    if source not in FOLDERS or name not in files:  # names are matched, never joined to a path
        raise FileNotFoundError("This case does not exist.")
    ev, intact = case.load(files[name])
    return ev, intact, previous_scan(ev, source)


def previous_scan(ev: Evidence, source: str) -> Evidence | None:
    older = [other for other in _all(source) if other.mint == ev.mint
             and other.scanned_at < ev.scanned_at]
    return max(older, key=lambda e: e.scanned_at, default=None)


def _all(source: str) -> Iterator[Evidence]:
    for path in FOLDERS[source].glob("*.json"):
        try:
            yield case.load(path)[0]
        except ValueError:
            continue  # not a case file


def list_cases(source: str) -> list[dict]:
    rows = []
    for path in FOLDERS[source].glob("*.json"):
        try:
            ev, _ = case.load(path)
        except ValueError:
            continue
        rows.append({"source": source, "file": path.name, "name": ev.name, "symbol": ev.symbol,
                     "mint": ev.mint, "scannedAt": ev.scanned_at,
                     "verdict": verdict(ev, analyze(ev)).level})
    return sorted(rows, key=lambda r: -r["scannedAt"])


# --- Routes -----------------------------------------------------------------

async def status(_: Request) -> JSONResponse:
    try:
        host, error = rpc_from_env().host, None
    except SourceError as exc:
        host, error = None, str(exc)
    return JSONResponse({"rpc": host, "publicRpc": f"https://{host}" == PUBLIC_RPC, "error": error,
                         "checks": [{"key": k, "label": v} for k, v in CHECKS.items()]})


async def cases(_: Request) -> JSONResponse:
    return JSONResponse(await run_in_threadpool(
        lambda: {source: list_cases(source) for source in FOLDERS}))


async def one_case(request: Request) -> JSONResponse:
    ev, intact, previous = await run_in_threadpool(
        read_case, request.path_params["source"], request.path_params["name"])
    return JSONResponse(analysis(ev, intact, previous))


async def open_case(request: Request) -> JSONResponse:
    ev, intact = case.load(json.dumps(await _json(request)))
    return JSONResponse(analysis(ev, intact))


async def all_traps(_: Request) -> JSONResponse:
    return JSONResponse(traps())


async def scan(request: Request) -> StreamingResponse:
    """Stream one JSON line per check, then the analysis."""
    mint = str((await _json(request)).get("mint", "")).strip()
    return StreamingResponse(iterate_in_threadpool(_scan_events(mint)),
                             media_type="application/x-ndjson")


def _scan_events(mint: str) -> Iterator[str]:
    events: queue.Queue = queue.Queue()

    def work():
        try:
            ev = collect(mint, rpc_from_env(), DexScreener(),
                         progress=lambda check, state: events.put({"check": check, "status": state}))
            previous = previous_scan(ev, "cases")
            path = case.save(ev, FOLDERS["cases"])
            events.put({"result": analysis(ev, True, previous), "file": path.name})
        except (SourceError, ValueError, OSError) as exc:
            events.put({"error": str(exc)})
        except Exception as exc:  # noqa: BLE001, never leave the page waiting
            events.put({"error": f"Unexpected error ({type(exc).__name__})."})
        events.put(None)

    threading.Thread(target=work, daemon=True).start()
    while (event := events.get()) is not None:
        yield json.dumps(event) + "\n"


async def report(request: Request) -> JSONResponse:
    body = await _json(request)
    ev, _, previous = await run_in_threadpool(read_case, body.get("source"), body.get("file"))
    findings = analyze(ev)
    result, briefing, error = verdict(ev, findings), None, "not requested"
    if body.get("ai"):
        try:
            briefing, error = await run_in_threadpool(ai.brief, ev, findings, result), None
        except RuntimeError as exc:
            error = str(exc)
    text = render_report(ev, findings, result, briefing, error,
                         compare(previous, ev) if previous else None)
    return JSONResponse({"markdown": text, "aiError": error if body.get("ai") else None,
                         "briefing": briefing and {"text": briefing.text, "model": briefing.model, "onCpu": briefing.on_cpu,
                                                   "rewritten": briefing.rewritten,
                                                   "warnings": briefing.warnings}})


async def _json(request: Request) -> dict:
    """Read a JSON body. The content type matters: browsers only let another site
    send it after asking permission, which this server never gives."""
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise ValueError("Send JSON.")
    body = await request.body()
    if len(body) > MAX_UPLOAD:
        raise ValueError("This file is too large to be a case.")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")  # noqa: TRY004, the page shows the message
    return data


async def refused(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=404 if isinstance(exc, FileNotFoundError)
                        else 400)


app = Starlette(
    routes=[
        Route("/api/status", status),
        Route("/api/traps", all_traps),
        Route("/api/cases", cases),
        Route("/api/cases/{source}/{name}", one_case),
        Route("/api/open", open_case, methods=["POST"]),
        Route("/api/scan", scan, methods=["POST"]),
        Route("/api/report", report, methods=["POST"]),
        Mount("/", StaticFiles(directory=ROOT / "app" / "static", html=True, check_dir=False)),
    ],
    middleware=[Middleware(SecurityHeaders),
                Middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])],
    exception_handlers={ValueError: refused, FileNotFoundError: refused},
)


def serve(port: int = 8765, open_browser: bool = True) -> None:
    url = f"http://127.0.0.1:{port}"
    print(f"[+] RugRadar is running on {url} (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
