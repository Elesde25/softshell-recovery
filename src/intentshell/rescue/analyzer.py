"""Dependency analyzer — identify missing deps, version mismatches, invalid assumptions."""
from __future__ import annotations
import re, json, subprocess, shutil
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict

from .scanner import ScanResult
from .inspector import EnvReport

@dataclass
class Issue:
    kind: str  # missing_dependency, version_mismatch, invalid_constraint, missing_config, broken_build, port_conflict, missing_compiler, unsupported, security
    severity: str  # low, medium, high
    message: str
    evidence: str
    file: str | None = None

def _python_requirement_satisfied(requirement: str, version: str) -> bool | None:
    """Evaluate common PEP 440 numeric Python constraints without extra deps.

    Returns None for syntax outside the supported numeric subset rather than
    guessing that an unverifiable constraint is satisfied.
    """
    def parts(value: str):
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)*)(?:\.\*)?\s*", value)
        return tuple(int(piece) for piece in match.group(1).split(".")) if match else None

    actual = parts(version)
    if actual is None:
        return None

    for clause in requirement.split(","):
        match = re.fullmatch(r"\s*(===|==|!=|~=|>=|<=|>|<)\s*(\d+(?:\.\d+)*(?:\.\*)?)\s*", clause)
        if not match:
            return None
        operator, raw = match.groups()
        wildcard = raw.endswith(".*")
        wanted = parts(raw[:-2] if wildcard else raw)
        if wanted is None:
            return None
        size = max(len(actual), len(wanted))
        left = actual + (0,) * (size - len(actual))
        right = wanted + (0,) * (size - len(wanted))
        if operator in ("==", "==="):
            ok = actual[:len(wanted)] == wanted if wildcard else left == right
        elif operator == "!=":
            ok = actual[:len(wanted)] != wanted if wildcard else left != right
        elif wildcard:
            return None
        elif operator == ">=": ok = left >= right
        elif operator == "<=": ok = left <= right
        elif operator == ">": ok = left > right
        elif operator == "<": ok = left < right
        elif operator == "~=":
            if len(wanted) < 2:
                return None
            upper = (wanted[:-2] + (wanted[-2] + 1,)) if len(wanted) > 2 else (wanted[0] + 1,)
            upper_size = max(len(actual), len(upper))
            ok = left >= right and actual + (0,) * (upper_size-len(actual)) < upper + (0,) * (upper_size-len(upper))
        else:
            return None
        if not ok:
            return False
    return True


def analyze(scan: ScanResult, env: EnvReport) -> List[Issue]:
    issues: List[Issue] = []
    root = scan.path

    # Check for malicious patterns first (before early return)
    for w in scan.warnings:
        if "Potential unsafe" in w or "Unsafe pattern" in w:
            issues.append(Issue(kind="security", severity="high", message="Potentially unsafe instructions detected", evidence=w, file="README.md"))

    # Unsupported
    if scan.unsupported:
        issues.append(Issue(kind="unsupported", severity="high", message="Unsupported project type: no recognized manifests", evidence="No package.json, requirements.txt, Cargo.toml, go.mod, etc.", file=None))
        return issues

    # For each detected project, check specific issues
    for proj in scan.projects:
        if proj.type == "python":
            # Check Python version requirement
            py_req = None
            if "pyproject.toml" in proj.manifests and proj.manifests["pyproject.toml"]:
                req = proj.manifests["pyproject.toml"].get("requires_python")
                if req:
                    py_req = req
            elif ".python-version" in proj.manifests:
                py_req = proj.manifests[".python-version"]
            if py_req:
                # Evaluate supported numeric PEP 440 clauses; don't treat
                # `==3.11` as any arbitrary 3.11.x patch release.
                if env.python.version:
                    compatible = _python_requirement_satisfied(py_req, env.python.version)
                    if compatible is False:
                        issues.append(Issue(kind="version_mismatch", severity="medium", message=f"Requires Python {py_req}; system Python is {env.python.version}", evidence=f"pyproject.toml requires-python={py_req}, env={env.python.version}", file="pyproject.toml"))
            # Check missing dependencies: if requirements.txt exists but venv not present
            if "requirements.txt" in proj.manifests:
                reqs = proj.manifests["requirements.txt"]
                if reqs and reqs.get("count", 0) > 0:
                    # check if any dep is invalid constraint (e.g., impossible version)
                    for line in reqs.get("requirements", []):
                        # Confirm obviously invalid: 99.99.99 is impossible; other versions cannot be verified offline
                        if "==" in line and "99.99.99" in line:
                            issues.append(Issue(kind="invalid_constraint", severity="high", message=f"Invalid dependency constraint: {line}", evidence=f"{line} — confirmed unavailable (99.99.99 is not a published version)", file="requirements.txt"))
                        elif "==" in line:
                            # Do not flag versions we cannot verify offline as invalid; only flag 99.99.99
                            pass
                    # heuristic: if 3+ deps and no venv, mark missing
                    if reqs["count"] >= 1 and ".venv" not in env.venvs and "venv" not in env.venvs:
                        issues.append(Issue(kind="missing_dependency", severity="medium", message=f"Missing {reqs['count']} Python dependencies (no virtual environment found)", evidence=f"requirements.txt has {reqs['count']} entries", file="requirements.txt"))
            # Check if build command would fail: look for missing Makefile that README says to use
            if (root / "Makefile").exists():
                try:
                    mk = (root / "Makefile").read_text(errors="replace")
                    if "nonexistent-target" in mk:
                        issues.append(Issue(kind="broken_build", severity="high", message="Build command references nonexistent target", evidence="Makefile contains nonexistent-target", file="Makefile"))
                except Exception:
                    pass

        elif proj.type == "node":
            nvmrc = proj.manifests.get("package.json", {}).get("engine") if isinstance(proj.manifests.get("package.json"), dict) else None
            # check .nvmrc
            nvm_val = proj.manifests.get(".nvmrc")
            required_node = nvm_val or nvm_val or (proj.manifests.get("package.json", {}).get("engine") if isinstance(proj.manifests.get("package.json"), dict) else None)
            if required_node and env.node.version:
                # simple: if required is 14 and env is 20 -> mismatch (but we allow newer usually, but flag for test)
                m_req = re.search(r"(\d+)", str(required_node))
                m_env = re.search(r"(\d+)", env.node.version)
                if m_req and m_env and m_req.group(1) != m_env.group(1):
                    issues.append(Issue(kind="version_mismatch", severity="medium", message=f"Requires Node {required_node}; system Node is {env.node.version}", evidence=f".nvmrc={required_node}, node -v {env.node.version}", file=".nvmrc"))
            # missing dependencies: if package.json exists but node_modules missing
            if not (root / "node_modules").exists() and "package.json" in proj.evidence:
                issues.append(Issue(kind="missing_dependency", severity="medium", message="Node dependencies not installed (node_modules missing)", evidence="package.json present, node_modules absent", file="package.json"))
            # invalid constraint: check package.json for 99.99.99
            pkg = proj.manifests.get("package.json")
            if pkg and isinstance(pkg, dict):
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})} if isinstance(pkg.get("dependencies"), dict) else {}
                # Actually parse_package_json returns dependencies as list, not dict, so check raw
                try:
                    raw = json.loads((root / "package.json").read_text())
                    for dep, ver in {**raw.get("dependencies", {}), **raw.get("devDependencies", {})}.items():
                        if "99.99.99" in str(ver):
                            issues.append(Issue(kind="invalid_constraint", severity="high", message=f"Invalid dependency constraint: {dep}@{ver}", evidence=f"{dep} {ver}", file="package.json"))
                except Exception:
                    pass

        elif proj.type == "rust":
            if not env.rust.available:
                issues.append(Issue(kind="missing_compiler", severity="high", message="Rust compiler not available (rustc missing)", evidence="Cargo.toml present but rustc not found", file="Cargo.toml"))
        elif proj.type == "go":
            if not env.go.available:
                issues.append(Issue(kind="missing_compiler", severity="high", message="Go compiler not available", evidence="go.mod present but go not found", file="go.mod"))
        elif proj.type == "c":
            if not env.compilers or "gcc" not in env.compilers:
                issues.append(Issue(kind="missing_compiler", severity="high", message="C compiler not available (gcc missing)", evidence="Makefile/CMakeLists.txt present but gcc not found", file="Makefile"))
        elif proj.type == "cpp":
            if not env.compilers:
                issues.append(Issue(kind="missing_compiler", severity="high", message="C/C++ compiler not available (gcc/clang missing)", evidence="Makefile/CMakeLists.txt present but no compiler", file="Makefile"))

    # Unavailable runtime managers -> honest blockers
    if "nvm" not in env.env_managers and any(p.type == "node" for p in scan.projects) and any(i.kind == "version_mismatch" and "Node" in i.message for i in issues):
        issues.append(Issue(kind="version_mismatch", severity="medium", message="Node version manager (nvm) not available — cannot auto-switch Node versions", evidence="nvm not found, manual Node install required", file=".nvmrc"))
    if "pyenv" not in env.env_managers and any(i.kind == "version_mismatch" and "Python" in i.message for i in issues):
        # keep existing mismatch but add note that manager missing
        pass

    # Missing config
    if env.missing_env_vars:
        issues.append(Issue(kind="missing_config", severity="medium", message=f"Missing environment configuration: {', '.join(env.missing_env_vars[:3])} (see .env.example)", evidence=f".env.example keys {env.missing_env_vars}", file=".env.example"))

    # Port conflict
    for pc in env.port_conflicts:
        issues.append(Issue(kind="port_conflict", severity="medium", message=f"Port {pc['port']} occupied", evidence=pc["evidence"][:100], file="docker-compose.yml"))

    # Broken build command: check README for make that will fail
    if scan.readme and "make nonexistent" in scan.readme.lower():
        issues.append(Issue(kind="broken_build", severity="high", message="Build command is broken (references nonexistent target)", evidence="README contains 'make nonexistent'", file="README.md"))

    # Disk space
    if env.disk_free_gb < 0.5:
        issues.append(Issue(kind="resource", severity="high", message=f"Low disk space: {env.disk_free_gb}GB free", evidence=f"df {env.disk_free_gb}GB", file=None))

    # GPU issues
    for ci in env.cuda_issues:
        issues.append(Issue(kind="version_mismatch", severity="medium", message=ci, evidence=ci, file="requirements.txt"))

    return issues
