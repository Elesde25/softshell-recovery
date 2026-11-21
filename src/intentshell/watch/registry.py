"""Application and log-source registry — persistent JSON, discovery-backed."""
from __future__ import annotations
import json, time, uuid
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional
from .config import watch_data_dir

REGISTRY_FILE = "registry.json"

@dataclass
class AppRecord:
    id: str
    name: str
    discovery_method: str  # apt/dpkg/systemd/docker/compose/projects/ai/rescue/manual
    executable: str | None
    service: str | None
    log_sources: List[str]
    monitoring: Dict
    discovered_at: str
    health_state: str  # unknown/healthy/degraded/failed
    adapters: List[str]
    health_endpoints: List[str]
    recipe: str | None = None
    project_type: str | None = None

def registry_path() -> Path:
    return watch_data_dir() / REGISTRY_FILE

def _locked_read_registry() -> List[Dict]:
    try:
        from .lock import atomic_read_json
        data = atomic_read_json(registry_path(), default=[])
        return data if isinstance(data, list) else []
    except Exception:
        p = registry_path()
        if not p.exists(): return []
        try: return json.loads(p.read_text(encoding="utf-8"))
        except: return []

def _locked_write_registry(records: List[Dict]):
    try:
        from .lock import atomic_write_json
        atomic_write_json(registry_path(), records)
    except Exception:
        p = registry_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

def load_registry() -> List[Dict]:
    return _locked_read_registry()

def save_registry(records: List[Dict]):
    _locked_write_registry(records)

def register_app(name: str, discovery_method: str, executable: str | None = None, service: str | None = None, log_sources: List[str] | None = None, recipe: str | None = None, health_endpoints: List[str] | None = None, project_type: str | None = None) -> Dict:
    records = load_registry()
    rec = {
        "id": str(uuid.uuid4())[:8],
        "name": name,
        "discovery_method": discovery_method,
        "executable": executable,
        "service": service,
        "log_sources": log_sources or [],
        "monitoring": {"enabled": True},
        "discovered_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "health_state": "unknown",
        "adapters": [],
        "health_endpoints": health_endpoints or [],
        "recipe": recipe,
        "project_type": project_type,
    }
    records.append(rec)
    save_registry(records)
    return rec

def upsert_discovered(apps: List[Dict]) -> int:
    """Merge discovery results into registry without duplicating manual entries."""
    regs = load_registry()
    existing_names = {r["name"] for r in regs}
    added = 0
    for app in apps:
        if app["name"] in existing_names:
            continue
        rec = {
            "id": str(uuid.uuid4())[:8],
            "name": app["name"],
            "discovery_method": app.get("method","manual"),
            "executable": app.get("executable"),
            "service": app.get("service"),
            "log_sources": app.get("log_sources", []),
            "monitoring": {"enabled": True},
            "discovered_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "health_state": app.get("health","unknown"),
            "adapters": [],
            "health_endpoints": app.get("health_endpoints", []),
            "project_type": app.get("project_type"),
            "recipe": app.get("recipe"),
        }
        # auto-detect log sources for known types
        if app.get("path"):
            # project: guess log locations
            p = Path(app["path"])
            candidates = [p / "logs" / "app.log", p / "log.txt", Path("/var/log") / f"{app['name']}.log"]
            rec["log_sources"] = [str(c) for c in candidates if str(c) not in rec["log_sources"]]
        regs.append(rec)
        added += 1
    if added:
        save_registry(regs)
    return added

def unregister_app(app_id: str) -> bool:
    records = load_registry()
    n = len(records)
    records = [r for r in records if r["id"] != app_id and r["name"] != app_id]
    if len(records) == n:
        return False
    save_registry(records)
    return True

def set_health(app_id: str, state: str):
    regs = load_registry()
    for r in regs:
        if r["id"] == app_id or r["name"] == app_id:
            r["health_state"] = state
            break
    save_registry(regs)
