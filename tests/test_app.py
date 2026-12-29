"""The local server: what the page receives, and what other sites are refused."""

import json
import shutil

import pytest
from starlette.testclient import TestClient

from app import main as server
from rugradar import case
from rugradar.collect import CHECKS
from rugradar.traps import TRAPS
from tests.fakechain import SCENARIOS, build

LOCAL = "http://127.0.0.1"


@pytest.fixture
def client(monkeypatch, tmp_path):
    """The server with its own cases folder and no access to the real .env."""
    monkeypatch.setitem(server.FOLDERS, "cases", tmp_path)
    monkeypatch.setattr("rugradar.__main__.dotenv_values", dict)
    monkeypatch.delenv("SOLANA_RPC_URL", raising=False)
    return TestClient(server.app, base_url=LOCAL)


@pytest.fixture
def chain(monkeypatch):
    """Plug a scenario behind the scan button."""
    def plug(name):
        mint, rpc, dex = SCENARIOS[name]()
        monkeypatch.setattr(server, "rpc_from_env", lambda: rpc)
        monkeypatch.setattr(server, "DexScreener", lambda: dex)
        return mint, rpc
    return plug


def scan(client, mint):
    lines = client.post("/api/scan", json={"mint": mint}).text.splitlines()
    return [json.loads(line) for line in lines]


# --- What the page receives --------------------------------------------------

@pytest.mark.parametrize("name", SCENARIOS)
def test_every_sample_opens(client, name):
    data = client.get(f"/api/cases/samples/{name}.json").json()
    assert data["intact"] and data["synthetic"] and len(data["checks"]) == len(CHECKS)
    assert sum(h["share"] for h in data["holders"]) <= 1
    assert all(f["trick"] and f["limits"] for f in data["findings"])
    known = {h["owner"] for h in data["holders"]} | {data["launch"] and data["launch"]["creator"]}
    known |= set((data["launch"] or {}).get("buyers", []))
    assert all(set(f["who"]) <= known for f in data["findings"])


def test_live_scan_is_streamed_then_saved(client, chain, tmp_path):
    mint, _ = chain("bundled_launch")
    events = scan(client, f"  {mint} ")
    assert [e["check"] for e in events[:-1:2]] == list(CHECKS)
    assert events[-1]["result"]["verdict"]["level"] == "CRITICAL"
    assert (tmp_path / events[-1]["file"]).exists() and (tmp_path / "audit.log").exists()
    (row,) = client.get("/api/cases").json()["cases"]
    assert row["file"] == events[-1]["file"] and row["verdict"] == "CRITICAL"


@pytest.mark.parametrize("mint, message", [("not an address", "not a Solana address"), ("", "not a")])
def test_bad_address_is_explained(client, chain, tmp_path, mint, message):
    chain("no_trap")
    (event,) = scan(client, mint)
    assert message in event["error"] and not list(tmp_path.glob("*.json"))


def test_a_crash_never_leaves_the_page_waiting(client, chain, monkeypatch):
    mint, _ = chain("no_trap")
    monkeypatch.setattr(server, "collect", lambda *_, **__: 1 / 0)
    assert scan(client, mint) == [{"error": "Unexpected error (ZeroDivisionError)."}]


def test_second_scan_is_compared_with_the_first(client, tmp_path):
    for name in ("liquidity_trap", "liquidity_trap_later"):
        shutil.copy(server.FOLDERS["samples"] / f"{name}.json", tmp_path)
    later = client.get("/api/cases/cases/liquidity_trap_later.json").json()
    first = client.get("/api/cases/cases/liquidity_trap.json").json()
    assert first["changes"] is None
    assert later["changes"][0]["direction"] == "worse"
    assert later["previousAt"] == first["scannedAt"]


def test_modified_case_is_opened_with_a_warning(client, tmp_path):
    case.write(build("honeypot"), tmp_path / "x.json")
    data = json.loads((tmp_path / "x.json").read_text(encoding="utf-8"))
    assert client.post("/api/open", json=data).json()["intact"]
    data["evidence"]["freeze_authority"] = None
    assert not client.post("/api/open", json=data).json()["intact"]


def test_report_without_ollama(client, monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:9")
    body = {"source": "samples", "file": "honeypot.json"}
    plain = client.post("/api/report", json=body).json()
    asked = client.post("/api/report", json=body | {"ai": True}).json()
    assert "Token Inspection Report" in plain["markdown"] and plain["aiError"] is None
    assert "Ollama is not running" in asked["aiError"] and asked["briefing"] is None


def test_the_page_and_its_catalogue(client):
    assert '<div id="root">' in client.get("/").text
    assert [t["id"] for t in client.get("/api/traps").json()] == list(TRAPS)
    assert client.get("/api/status").json()["publicRpc"] is True


def test_the_key_is_never_sent_to_the_page(client, monkeypatch):
    monkeypatch.setattr("rugradar.__main__.dotenv_values",
                        lambda: {"SOLANA_RPC_URL": "https://rpc.example.com/?api-key=SECRET"})
    reply = client.get("/api/status")
    assert reply.json()["rpc"] == "rpc.example.com" and "SECRET" not in reply.text


# --- What other sites are refused --------------------------------------------

def test_other_host_names_are_refused(client):
    """DNS rebinding: a hostile domain that points to 127.0.0.1."""
    assert client.get("/api/cases", headers={"host": "evil.example"}).status_code == 400


def test_another_site_cannot_start_a_scan(client):
    """A form or a simple fetch can only send these types without permission."""
    for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data"):
        reply = client.post("/api/scan", content='{"mint": "x"}', headers={"content-type": kind})
        assert reply.status_code == 400
    asked = client.options("/api/scan", headers={"origin": "https://evil.example",
                                                 "access-control-request-method": "POST"})
    assert "access-control-allow-origin" not in asked.headers


@pytest.mark.parametrize("path", ["cases/..%2f..%2f.env", "cases/%2e%2e%2f.env", "..%2f/README.md",
                                  "samples/nope.json", "etc/passwd"])
def test_only_known_case_files_are_served(client, path):
    assert client.get(f"/api/cases/{path}").status_code == 404


@pytest.mark.parametrize("body", ["{}", "[]", "oops", '{"evidence": 3}'])
def test_invalid_case_is_refused(client, body):
    reply = client.post("/api/open", content=body, headers={"content-type": "application/json"})
    assert reply.status_code == 400 and reply.json()["error"]


def test_nothing_is_loaded_from_outside(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "default-src 'self'" in policy and "http" not in policy and "unsafe-eval" not in policy
    page = client.get("/").text
    assert "https://" not in page and "http://" not in page


def test_an_update_is_never_hidden_by_the_browser_cache(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
