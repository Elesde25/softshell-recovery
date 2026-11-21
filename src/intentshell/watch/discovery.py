"""Discovery — APT/dpkg, systemd, Docker/Compose, projects, AI, rescue/manual with persistent registry."""
from __future__ import annotations
import subprocess, json, re
from pathlib import Path
from typing import List, Dict

def _run(cmd: List[str], timeout: int = 5) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return ""

def discover_apt() -> List[Dict]:
    found = []
    txt = _run(["dpkg","-l"])
    if txt:
        for line in txt.splitlines():
            # look for softshell/intentshell, but also general apps with services
            if line.startswith("ii"):
                parts = line.split()
                if len(parts) >= 2:
                    name = parts[1].split(":")[0]
                    # heuristic: if package has service, include
                    if name in ("softshell","intentshell","docker.io","ollama","nginx","postgresql"):
                        found.append({"name": name, "method":"apt","executable": name, "health":"unknown"})
    # apt history for recently installed
    hist = Path("/var/log/apt/history.log")
    if hist.exists():
        try:
            txt2 = hist.read_text(errors="replace")[-5000:]
            for m in re.findall(r"Install:\s*([a-z0-9_.-]+)", txt2[-2000:]):
                if m not in [f["name"] for f in found]:
                    found.append({"name": m, "method":"apt","executable": m})
        except Exception:
            pass
    return found[:20]

def discover_systemd() -> List[Dict]:
    found = []
    for scope in [["systemctl","--user","list-units","--type=service","--no-pager"],["systemctl","list-units","--type=service","--no-pager"]]:
        txt = _run(scope)
        if not txt:
            continue
        for line in txt.splitlines():
            if ".service" in line:
                svc = line.split()[0].strip()
                # filter to interesting ones
                if any(k in svc for k in ["softshell","intentshell","docker","ollama","nginx","watch"]):
                    found.append({"name": svc.replace(".service",""), "method":"systemd","service": svc, "executable": svc})
                # also generic: include if running
                elif "running" in line.lower() and svc not in [f.get("service") for f in found]:
                    # limit to avoid spam — only first 10 generic
                    if len([f for f in found if f["method"]=="systemd"]) < 10:
                        found.append({"name": svc.replace(".service",""), "method":"systemd","service": svc})
        if found:
            break
    return found[:15]

def discover_docker() -> List[Dict]:
    found = []
    txt = _run(["docker","ps","--format","{{.Names}} {{.Image}} {{.Status}}"])
    if txt.strip():
        for line in txt.splitlines()[:15]:
            parts = line.split()
            if parts:
                name = parts[0]
                image = parts[1] if len(parts)>1 else ""
                found.append({"name": name, "method":"docker","executable": name, "image": image, "health":"unknown"})
    # stopped but exist
    txt2 = _run(["docker","ps","-a","--format","{{.Names}} {{.Status}}"])
    if txt2.strip():
        for line in txt2.splitlines()[:10]:
            if "Exited (1)" in line or "unhealthy" in line.lower():
                name = line.split()[0]
                if name not in [f["name"] for f in found]:
                    found.append({"name": name, "method":"docker","executable": name, "health":"failed"})
    return found[:15]

def discover_compose() -> List[Dict]:
    found = []
    roots = [Path.home() / "projects", Path.home() / "compose", Path.cwd()]
    for root in roots:
        if not root.exists():
            continue
        try:
            for pat in ["docker-compose.yml","docker-compose.yaml","compose.yml","compose.yaml"]:
                for p in root.rglob(pat):
                    if len(found) >= 10:
                        break
                    # cap depth: ignore too deep
                    if len(p.relative_to(root).parts) > 6:
                        continue
                    found.append({"name": p.parent.name, "method":"compose","compose_file": str(p), "executable": str(p)})
                    # try to parse services (very lightweight)
                    try:
                        txt = p.read_text(errors="replace")[:2000]
                        for svc in re.findall(r"^\s{2}(\w+):\s*$", txt, flags=re.MULTILINE):
                            if svc not in ("services","version"):
                                found.append({"name": svc, "method":"compose_service","compose_file": str(p)})
                    except Exception:
                        pass
        except Exception:
            continue
    return found[:15]

def discover_projects() -> List[Dict]:
    found = []
    roots = [Path.home() / "projects", Path.home() / "src", Path.home() / "code", Path.cwd()]
    markers = ["package.json","pyproject.toml","requirements.txt","Cargo.toml","go.mod","Makefile","CMakeLists.txt","Dockerfile"]
    for root in roots:
        if not root.exists() or not root.is_dir():
            continue
        try:
            # bounded: max 50 dirs, max depth 4
            candidates = []
            for marker in markers:
                for p in root.rglob(marker):
                    if len(candidates) > 40:
                        break
                    try:
                        rel = p.relative_to(root)
                        if len(rel.parts) > 5:
                            continue
                        candidates.append(p.parent)
                    except Exception:
                        continue
            for proj in candidates[:20]:
                # determine type
                files = [f.name for f in proj.iterdir()] if proj.exists() else []
                ptype = "mixed"
                if "package.json" in files: ptype="node"
                elif "pyproject.toml" in files or "requirements.txt" in files: ptype="python"
                elif "Cargo.toml" in files: ptype="rust"
                elif "go.mod" in files: ptype="go"
                found.append({"name": proj.name, "method":"projects","path": str(proj), "project_type": ptype, "executable": str(proj)})
        except Exception:
            continue
    return found[:20]

def discover_ai() -> List[Dict]:
    found = []
    # probe helpers
    try:
        from ..ai.providers import discover_providers
        provs = discover_providers()
        for p in provs:
            if p.get("available"):
                found.append({"name": p.get("name","ai"), "method":"ai","endpoint": p.get("endpoint"), "health":"healthy"})
            else:
                found.append({"name": p.get("name","ai"), "method":"ai","endpoint": p.get("endpoint"), "health":"unreachable"})
    except Exception:
        pass
    # also check ollama/lm-studio processes
    for name in ["ollama","lemonade","lm-studio"]:
        txt = _run(["pgrep","-a", name])
        if txt.strip():
            if name not in [f["name"] for f in found]:
                found.append({"name": name, "method":"ai","executable": name})
    return found

def discover_rescue() -> List[Dict]:
    found = []
    # rescue journal stores previous projects
    try:
        from pathlib import Path as P
        import os
        base = os.environ.get("XDG_DATA_HOME") or str(P.home() / ".local" / "share")
        jr = P(base) / "intentshell" / "rescue"
        if jr.exists():
            for p in jr.glob("journal-*.json"):
                try:
                    data = json.loads(p.read_text(errors="replace")[:5000])
                    repo = data.get("repo_path") or data.get("project")
                    if repo:
                        found.append({"name": Path(repo).name, "method":"rescue","path": repo})
                except Exception:
                    continue
    except Exception:
        pass
    return found[:10]

def discover_all(include_manual: bool = True) -> List[Dict]:
    """Aggregate all discovery — bounded, not recursive FS scan."""
    all_found = []
    for fn in [discover_apt, discover_systemd, discover_docker, discover_compose, discover_projects, discover_ai, discover_rescue]:
        try:
            res = fn()
            for r in res:
                if r["name"] not in [x["name"] for x in all_found]:
                    all_found.append(r)
        except Exception:
            continue
    # manual registry entries are persistent — loaded separately in registry.py
    return all_found[:50]

# For CLI: expose names
DISCOVERY_METHODS = ["apt","systemd","docker","compose","projects","ai","rescue","manual"]
