"""Append-only audit log (JSONL) with simple size-based rotation."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .config import data_dir

__all__ = ["audit", "audit_path", "read_audit"]

_MAX_BYTES = 1_000_000
_KEEP = 3


def audit_path() -> Path:
    return data_dir() / "audit.log"


def audit(event: dict) -> None:
    """Append one event. Never raises."""
    try:
        p = audit_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists() and p.stat().st_size > _MAX_BYTES:
            _rotate(p)
        event = dict(event)
        event.setdefault("ts", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _rotate(p: Path) -> None:
    for i in range(_KEEP - 1, 0, -1):
        src = p.with_suffix(f".log.{i}")
        dst = p.with_suffix(f".log.{i + 1}")
        try:
            if src.exists():
                src.rename(dst)
        except OSError:
            pass
    try:
        p.rename(p.with_suffix(".log.1"))
    except OSError:
        pass


def read_audit(limit: int = 50) -> list[dict]:
    p = audit_path()
    if not p.exists():
        return []
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out
