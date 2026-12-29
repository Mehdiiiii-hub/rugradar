"""Case files: save the evidence, replay it later, notice if it was edited."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from rugradar.models import Evidence


def fingerprint(evidence: dict) -> str:
    """SHA-256 of the evidence in a canonical form."""
    canonical = json.dumps(evidence, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def identity(ev: Evidence) -> str:
    """The fingerprint written in the audit log. A file saved by an older version keeps
    its own, even though its evidence now has more fields."""
    return ev.file_sha256 or fingerprint(ev.to_dict())


def save(ev: Evidence, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    when = datetime.fromtimestamp(ev.scanned_at, UTC)
    path = folder / f"{when:%Y%m%d-%H%M%S}_{ev.mint[:8]}.json"
    write(ev, path)
    with (folder / "audit.log").open("a", encoding="utf-8") as log:
        log.write(f"{when.isoformat()} mint={ev.mint} rpc={ev.rpc_host} "
                  f"file={path.name} sha256={fingerprint(ev.to_dict())}\n")
    return path


def write(ev: Evidence, path: Path) -> None:
    data = ev.to_dict()
    path.write_text(json.dumps({"sha256": fingerprint(data), "evidence": data}, indent=2,
                               ensure_ascii=False) + "\n", encoding="utf-8")


def load(source: Path | str | bytes) -> tuple[Evidence, bool]:
    """Read a case file. The boolean is False if the evidence was modified."""
    text = source.read_text(encoding="utf-8") if isinstance(source, Path) else source
    try:
        data = json.loads(text)
        ev = Evidence.from_dict(data["evidence"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"not a RugRadar case file ({type(exc).__name__})") from None
    ev.file_sha256 = fingerprint(data["evidence"])
    return ev, data.get("sha256") == ev.file_sha256
