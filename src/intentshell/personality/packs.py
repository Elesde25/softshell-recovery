"""Community personality pack format — validation, install, export, etc."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import List, Tuple

from ..config import MASCOTS, INTENSITIES, config_dir, data_dir

PACK_VERSION = 1
REQUIRED_FIELDS = {"pack_version", "id", "name", "lines"}

def pack_dirs() -> List[Path]:
    dirs = []
    for base in [config_dir(), Path.home() / ".config" / "softshell", Path.home() / ".config" / "intentshell"]:
        d = base / "personalities"
        if d not in dirs:
            dirs.append(d)
    return dirs

def primary_pack_dir() -> Path:
    return config_dir() / "personalities"

def validate_pack(data: dict) -> Tuple[bool, str]:
    if not isinstance(data, dict):
        return False, "Pack must be a JSON object"
    if data.get("pack_version") != PACK_VERSION:
        return False, f"pack_version must be {PACK_VERSION}"
    for f in REQUIRED_FIELDS:
        if f not in data:
            return False, f"Missing required field: {f}"
    pid = data.get("id")
    if not isinstance(pid, str) or not pid.strip() or "/" in pid or "\\" in pid:
        return False, "id must be a safe string (no slashes)"
    if any(k in data for k in ("risk", "exec", "approval", "command", "sudo", "action")):
        return False, "Pack must not contain technical override fields"
    lines = data.get("lines")
    if not isinstance(lines, dict):
        return False, "lines must be an object mapping category -> list"
    total = 0
    for cat, arr in lines.items():
        if not isinstance(arr, list):
            return False, f"Category {cat!r} must be a list"
        for item in arr:
            if not isinstance(item, dict) or "text" not in item:
                return False, f"Each line in {cat!r} must be an object with 'text'"
            if not isinstance(item["text"], str) or not item["text"].strip():
                return False, f"Empty text in {cat!r}"
            if "intensity" in item and item["intensity"] not in INTENSITIES:
                return False, f"Invalid intensity {item['intensity']!r} in {cat!r}"
            if len(item["text"]) > 400:
                return False, f"Line too long in {cat!r} (max 400)"
            total += 1
    if total == 0:
        return False, "Pack must contain at least one line"
    return True, "ok"

def install_pack(path: Path | str, overwrite: bool = False) -> Tuple[bool, str]:
    src = Path(path)
    if not src.exists():
        return False, f"File not found: {src}"
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"Invalid JSON: {e}"
    ok, msg = validate_pack(data)
    if not ok:
        return False, msg
    dest_dir = primary_pack_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{data['id']}.json"
    if dest.exists() and not overwrite:
        return False, f"Pack {data['id']} already exists (use overwrite)"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return True, f"Installed {data['id']} → {dest}"

def list_packs() -> List[dict]:
    out = []
    for d in pack_dirs():
        if not d.exists():
            continue
        for f in d.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                ok, _ = validate_pack(data)
                out.append({"path": str(f), "id": data.get("id"), "name": data.get("name"), "author": data.get("author", ""), "valid": ok})
            except Exception:
                out.append({"path": str(f), "id": f.stem, "name": f.stem, "valid": False})
    # dedup by id, prefer first (primary dir wins)
    by_id = {}
    for p in out:
        if p["id"] not in by_id:
            by_id[p["id"]] = p
    return list(by_id.values())

def remove_pack(pack_id: str) -> Tuple[bool, str]:
    dest_dir = primary_pack_dir()
    p = dest_dir / f"{pack_id}.json"
    if p.exists():
        p.unlink()
        return True, f"Removed {pack_id}"
    return False, f"Pack not found: {pack_id}"

def export_pack(pack_id: str, dest: Path | str) -> Tuple[bool, str]:
    for d in pack_dirs():
        f = d / f"{pack_id}.json"
        if f.exists():
            shutil.copy(f, Path(dest))
            return True, f"Exported {pack_id} → {dest}"
    return False, f"Pack not found: {pack_id}"

def disable_pack(pack_id: str) -> Tuple[bool, str]:
    src = primary_pack_dir() / f"{pack_id}.json"
    if not src.exists():
        return False, f"Pack not found: {pack_id}"
    dst = primary_pack_dir() / f"{pack_id}.disabled"
    src.rename(dst)
    return True, f"Disabled {pack_id}"

def enable_pack(pack_id: str) -> Tuple[bool, str]:
    src = primary_pack_dir() / f"{pack_id}.disabled"
    if not src.exists():
        return False, f"Disabled pack not found: {pack_id}"
    dst = primary_pack_dir() / f"{pack_id}.json"
    src.rename(dst)
    return True, f"Enabled {pack_id}"

def validate_file(path: Path | str) -> Tuple[bool, str]:
    p = Path(path)
    if not p.exists():
        return False, "File not found"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"Invalid JSON: {e}"
    return validate_pack(data)
