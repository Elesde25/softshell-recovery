"""Manifest parsers — read project evidence, never trust it blindly."""
from __future__ import annotations
import json, re, pathlib, configparser, os
from pathlib import Path

def parse_package_json(p: Path) -> dict | None:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {
            "engine": data.get("engines", {}).get("node"),
            "dependencies": list(data.get("dependencies", {}).keys()),
            "devDependencies": list(data.get("devDependencies", {}).keys()),
            "scripts": data.get("scripts", {}),
            "has_lock": (p.parent / "package-lock.json").exists() or (p.parent / "yarn.lock").exists() or (p.parent / "pnpm-lock.yaml").exists(),
        }
    except Exception:
        return None

def parse_requirements(p: Path) -> dict | None:
    try:
        lines = [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
        return {"requirements": lines, "count": len(lines)}
    except Exception:
        return None

def parse_pyproject(p: Path) -> dict | None:
    try:
        # minimal TOML parsing without dependency
        text = p.read_text(encoding="utf-8")
        # try tomllib if available
        try:
            import tomllib
            data = tomllib.loads(text.encode() if isinstance(text, str) else text)
        except Exception:
            data = {}
        # fallback: simple version extraction
        m = re.search(r'requires-python\s*=\s*["\']([^"\']+)["\']', text)
        return {"requires_python": m.group(1) if m else None, "raw": data}
    except Exception:
        return None

def parse_cargo(p: Path) -> dict | None:
    try:
        text = p.read_text(encoding="utf-8")
        m = re.search(r'^\s*version\s*=\s*"([^"]+)"', text, re.MULTILINE)
        return {"version": m.group(1) if m else None}
    except Exception:
        return None

def parse_go_mod(p: Path) -> dict | None:
    try:
        text = p.read_text(encoding="utf-8")
        m = re.search(r'^go\s+(\d+\.\d+)', text, re.MULTILINE)
        return {"go_version": m.group(1) if m else None}
    except Exception:
        return None

def parse_makefile(p: Path) -> dict | None:
    try:
        text = p.read_text(encoding="utf-8")
        return {"has_build": "build" in text.lower(), "lines": text.splitlines()[:20]}
    except Exception:
        return None

def parse_dockerfile(p: Path) -> dict | None:
    try:
        text = p.read_text(encoding="utf-8")
        return {"from": re.search(r'^FROM\s+(.+)', text, re.MULTILINE | re.IGNORECASE).group(1) if re.search(r'^FROM\s+(.+)', text, re.MULTILINE | re.IGNORECASE) else None}
    except Exception:
        return None

def parse_dotenv_example(p: Path) -> dict | None:
    try:
        lines = [l for l in p.read_text(encoding="utf-8").splitlines() if "=" in l and not l.strip().startswith("#")]
        return {"keys": [l.split("=",1)[0].strip() for l in lines]}
    except Exception:
        return None
