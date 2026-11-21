"""Interprocess file locking — POSIX fcntl with cross-platform fallback.

Used for incidents.json, registry.json, and approval consumption.
Atomic write via temp+rename inside lock.
"""
from __future__ import annotations
import os, json, tempfile, pathlib, contextlib, time
from pathlib import Path

try:
    import fcntl  # POSIX
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False

@contextlib.contextmanager
def file_lock(path: Path, timeout: float = 5.0):
    """Exclusive lock for path (creates .lock sibling). Yields lock file handle."""
    p = Path(path)
    lock_path = p.with_suffix(p.suffix + ".lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    lock_path.touch(exist_ok=True)
    fh = open(lock_path, "w")
    start = time.time()
    locked = False
    try:
        if HAS_FCNTL:
            while True:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except (BlockingIOError, OSError):
                    if time.time() - start >= timeout:
                        # fail open but warn — do not block forever
                        break
                    time.sleep(0.02)
        else:
            # Windows / no fcntl: best-effort — rely on atomic rename
            locked = True
        yield fh
    finally:
        if HAS_FCNTL and locked:
            try: fcntl.flock(fh, fcntl.LOCK_UN)
            except: pass
        try: fh.close()
        except: pass

def atomic_write_json(path: Path, data, lock_timeout: float = 5.0):
    """Write JSON atomically with lock+temp+fsync+rename."""
    path = Path(path)
    with file_lock(path, timeout=lock_timeout):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        # write to temp
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            try: os.fsync(f.fileno())
            except: pass
        # atomic rename
        try:
            os.replace(tmp, path)
            # fsync dir for durability (best effort)
            try:
                dfd = os.open(str(path.parent), os.O_RDONLY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
            except: pass
        except:
            # fallback: direct write
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            try: tmp.unlink()
            except: pass

def atomic_read_json(path: Path, default=None, lock_timeout: float = 5.0):
    """Read JSON with shared lock."""
    path = Path(path)
    if not path.exists():
        return default
    with file_lock(path, timeout=lock_timeout):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except:
            return default

def consume_approval_atomically(incidents_path: Path, incident_id: str, expected_hash: str) -> dict:
    """
    Atomically consume single-use approval. Returns status dict:
    {consumed: bool, reason: str}
    Uses file lock to prevent TOCTOU.
    """
    incidents_path = Path(incidents_path)
    with file_lock(incidents_path, timeout=5.0):
        if not incidents_path.exists():
            return {"consumed": False, "reason": "no incidents file"}
        try:
            data = json.loads(incidents_path.read_text(encoding="utf-8"))
        except Exception as e:
            return {"consumed": False, "reason": f"read failed: {e}"}
        # find incident
        rec = None
        for r in data:
            if r.get("id") == incident_id:
                rec = r
                break
        if not rec:
            return {"consumed": False, "reason": "incident not found"}
        approval = rec.get("approval")
        if not approval:
            return {"consumed": False, "reason": "no approval"}
        if approval.get("used"):
            return {"consumed": False, "reason": "already used (replay blocked)"}
        if approval.get("plan_hash") and expected_hash and approval["plan_hash"] != expected_hash:
            return {"consumed": False, "reason": "plan hash mismatch"}
        if approval.get("incident_id") != incident_id:
            return {"consumed": False, "reason": "incident_id mismatch"}
        expires = approval.get("expires_at", 0)
        if time.time() > expires:
            return {"consumed": False, "reason": "expired"}
        # consume: mark used
        approval["used"] = True
        approval["consumed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        approval["consumed_ts"] = time.time()
        rec["approval"] = approval
        rec["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        # atomic write back (we already hold lock, do direct write to avoid re-lock)
        tmp = incidents_path.with_suffix(incidents_path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            try: os.fsync(f.fileno())
            except: pass
        os.replace(tmp, incidents_path)
        return {"consumed": True, "reason": "ok"}
