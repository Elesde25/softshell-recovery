"""Repair journal — persistent execution log."""
from __future__ import annotations
import json, time, os
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict

def _journal_path(project_path: str | Path | None = None) -> Path:
    from ..config import data_dir
    import hashlib
    base = data_dir() / "rescue"
    base.mkdir(parents=True, exist_ok=True)
    if project_path:
        # per-project journal: use hash of full path for uniqueness
        safe = hashlib.sha256(str(project_path).encode()).hexdigest()[:16]
        return base / f"journal-{safe}.json"
    return base / "journal.json"

@dataclass
class JournalEntry:
    timestamp: str
    step_id: int
    title: str
    operation: str
    status: str  # pending, success, failed, skipped, rolled_back
    output: str = ""
    error: str = ""
    duration_ms: int = 0

class Journal:
    def __init__(self, project_path: str | Path | None = None):
        self.path = _journal_path(project_path)
        self.entries: List[Dict] = []
        self.load()

    def load(self):
        if self.path.exists():
            try:
                self.entries = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self.entries = []

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.entries, indent=2), encoding="utf-8")
        except Exception:
            pass

    def add(self, entry: JournalEntry):
        self.entries.append(asdict(entry))
        self.save()

    def history(self, limit=50) -> List[Dict]:
        return self.entries[-limit:]

    def clear(self):
        self.entries = []
        self.save()

    def last_plan(self) -> Dict | None:
        # Store plan as special entry with step_id 0
        for e in reversed(self.entries):
            if e.get("title") == "__plan__":
                return e.get("plan")
        return None
