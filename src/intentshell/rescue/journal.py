"""Repair journal — persistent execution log."""
from __future__ import annotations
import json, time, os, tempfile
from pathlib import Path
from dataclasses import dataclass, field, asdict
import uuid
from typing import List, Dict

def _journal_path(project_path: str | Path | None = None) -> Path:
    from ..config import data_dir
    base = data_dir() / "rescue"
    base.mkdir(parents=True, exist_ok=True)
    if project_path:
        # per-project journal
        safe = str(project_path).replace("/", "_").replace(" ", "_")[:60]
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
        if not self.path.exists():
            self.entries = []
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
                raise ValueError("journal root must be a list of entry objects")
            self.entries = payload
        except Exception as exc:
            # Never turn an unreadable history into an empty one: that silently
            # discards the audit trail and can make a later rollback unsafe.
            raise RuntimeError(f"Rescue journal is unreadable; preserved at {self.path}: {exc}") from exc

    def save(self):
        """Atomically persist history; propagate failures instead of reporting success."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self.entries, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
            try:
                directory_fd = os.open(self.path.parent, os.O_RDONLY)
                try: os.fsync(directory_fd)
                finally: os.close(directory_fd)
            except OSError:
                # Some filesystems do not support directory fsync; the atomic
                # replace still ensures readers see the previous or complete file.
                pass
        except Exception:
            try: os.unlink(temp_name)
            except OSError: pass
            raise

    def add(self, entry: JournalEntry, *, plan_id: str | None = None,
            attempt_id: str | None = None, operation_id: str | None = None):
        record = asdict(entry)
        if plan_id:
            record["plan_id"] = plan_id
        if attempt_id:
            record["attempt_id"] = attempt_id
        if operation_id:
            record["operation_id"] = operation_id
        self.entries.append(record)
        self.save()

    def append_event(self, event: Dict):
        """Persist one append-only lifecycle event before proceeding."""
        record = {"event_id": str(uuid.uuid4()), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), **event}
        self.entries.append(record)
        self.save()
        return record

    def start_verification(self, *, plan_id: str | None = None) -> str:
        plan_entry = self.last_plan_entry()
        attempt_id = uuid.uuid4().hex
        self.append_event({"event_type": "verification_started", "plan_id": plan_id or (plan_entry or {}).get("plan_id"),
                           "attempt_id": attempt_id, "status": "running"})
        return attempt_id

    def record_verification(self, result: Dict, *, plan_id: str | None = None,
                            attempt_id: str | None = None, operation_id: str | None = None) -> Dict:
        """Append complete normalized verification evidence; prior attempts are never replaced."""
        from .presentation import present_verification
        plan_entry = self.last_plan_entry()
        contract = result.get("outcome_contract") if isinstance(result.get("outcome_contract"), dict) else {}
        verification = contract.get("verification") if isinstance(contract.get("verification"), dict) else {}
        checks = result.get("checks") or verification.get("checks") or {}
        presentations = {str(name): present_verification(outcome=contract or result, check=check,
            plan_id=plan_id or contract.get("plan_id"), attempt_id=attempt_id,
            operation_id=operation_id, repair_category=str(name)).to_dict()
            for name, check in checks.items() if isinstance(check, dict)}
        view = present_verification(outcome=contract or result, plan_id=plan_id or contract.get("plan_id"),
            attempt_id=attempt_id, operation_id=operation_id).to_dict()
        return self.append_event({"event_type": "verification_completed",
            "plan_id": plan_id or contract.get("plan_id") or (plan_entry or {}).get("plan_id"),
            "attempt_id": attempt_id or contract.get("attempt_id") or (plan_entry or {}).get("attempt_id"),
            "operation_id": operation_id, "status": contract.get("status", result.get("status", "unavailable")),
            "verification_version": int(contract.get("schema_version", 1)),
            "verification_method": verification.get("method"),
            "expected": verification.get("expected"), "actual": verification.get("actual"),
            "verification": contract or result, "checks": checks,
            "presentations": presentations, "presentation": view,
            "evidence": verification.get("evidence", verification.get("observations", [])),
            "limitations": verification.get("limitations", verification.get("confidence_limitations", [])),
            "observations": result.get("details", []),
            "checked_at": verification.get("checked_at") or result.get("checked_at")})

    def recover_interrupted(self) -> List[Dict]:
        """Mark started operations lacking a durable terminal event; never rerun them."""
        starts = {}
        terminal = set()
        attempt_starts = {}
        attempt_terminal = set()
        for entry in self.entries:
            attempt_id = entry.get("attempt_id")
            if (entry.get("event_type") in ("attempt_started", "rollback_started", "verification_started") or
                (entry.get("title") == "__plan__" and entry.get("status") == "pending")) and attempt_id:
                attempt_starts[attempt_id] = entry
            elif entry.get("event_type") in ("attempt_completed", "attempt_interrupted", "rollback_completed", "verification_completed") and attempt_id:
                attempt_terminal.add(attempt_id)
            opid = entry.get("operation_id")
            if not opid:
                continue
            if entry.get("event_type") == "operation_started":
                starts[opid] = entry
            elif entry.get("event_type") in ("operation_completed", "operation_interrupted") or (
                entry.get("status") in ("success", "failed", "rolled_back", "skipped")
                and entry.get("title") != "__plan__"
            ):
                terminal.add(opid)
        recovered = []
        for opid, started in starts.items():
            if opid not in terminal:
                event = self.append_event({"event_type": "operation_interrupted", "status": "interrupted",
                    "plan_id": started.get("plan_id"), "attempt_id": started.get("attempt_id"),
                    "operation_id": opid, "operation": started.get("operation"),
                    "detail": "Process ended after durable start record; completion is unknown and operation was not replayed"})
                recovered.append(event)
        for attempt_id, started in attempt_starts.items():
            if attempt_id not in attempt_terminal:
                event = self.append_event({"event_type": "attempt_interrupted", "status": "interrupted",
                    "plan_id": started.get("plan_id"), "attempt_id": attempt_id,
                    "detail": "Attempt ended without a durable terminal record; no execution was resumed"})
                recovered.append(event)
        return recovered

    def history(self, limit=50) -> List[Dict]:
        return self.entries[-limit:]

    def clear(self):
        self.entries = []
        self.save()

    def last_plan_entry(self) -> Dict | None:
        """Return the most recent persisted plan record, including its execution identity."""
        for entry in reversed(self.entries):
            if entry.get("title") == "__plan__" and isinstance(entry.get("plan"), dict):
                return entry
        return None

    def last_plan(self) -> Dict | None:
        # Backward-compatible plan-only view.
        entry = self.last_plan_entry()
        return entry.get("plan") if entry else None
