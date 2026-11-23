"""Read-only project verification using typed repair-specific contracts.

This module deliberately never runs application startup, tests, build scripts,
or package-manager scripts. Use ``verify_repair`` for a specific registered contract.
"""
from __future__ import annotations
from pathlib import Path
from typing import Dict
import subprocess, time
from .verification_matrix import CONTRACTS as VERIFICATION_CONTRACTS, verify_repair


def _resolve_project_python(_root):
    """Legacy compatibility hook; generic verification deliberately resolves no project runtime."""
    return None


def verify(project_path: str | Path, plan: Dict | None = None) -> Dict:
    """Run supported read-only checks; application health stays unverified by default."""
    root = Path(project_path).resolve()
    has_python = (root / "requirements.txt").is_file() or (root / "pyproject.toml").is_file()
    has_node = (root / "package.json").is_file()
    checks = {}
    if has_python:
        venv = next((name for name in (".venv-rescue", ".venv", "venv") if (root / name).exists()), ".venv-rescue")
        checks["python_venv"] = verify_repair(root, "python_venv", resource=venv)
        checks["python_dependencies"] = verify_repair(root, "python_dependencies", resource=venv)
        checks["python_build"] = verify_repair(root, "python_build")
    else:
        for key, category in (("python_venv", "python_venv"), ("python_dependencies", "python_dependencies"), ("python_build", "python_build")):
            check = verify_repair(root, category)
            check["status"] = "NOT_APPLICABLE"
            checks[key] = check
    checks["node_dependencies"] = verify_repair(root, "node_dependencies")
    if not has_node: checks["node_dependencies"]["status"] = "NOT_APPLICABLE"

    # A caller may provide typed contract data, never a free-form command string.
    plan_data = plan.to_dict() if hasattr(plan, "to_dict") else plan
    contracts = plan_data.get("verification_contracts", []) if isinstance(plan_data, dict) else []
    for index, spec in enumerate(contracts):
        key = f"plan_{index + 1}"
        if not isinstance(spec, dict) or not spec.get("category"):
            checks[key] = {"type":"unknown", "version":1, "status":"UNAVAILABLE", "expected":None,
                "actual":None, "evidence":[], "evidence_source":"malformed typed contract",
                "confidence_limitations":["No free-form command is accepted."], "failure_detail":"Malformed contract", "read_only":True}
            continue
        checks[key] = verify_repair(root, spec["category"], resource=spec.get("resource"),
            expected=spec.get("expected"), expected_sha256=spec.get("expected_sha256"))

    failed = any(check.get("status") == "FAILED" for check in checks.values())
    app_health = {"type":"application_health", "version":1,
        "status":"UNAVAILABLE", "expected":"Independent application health evidence",
        "actual":None, "evidence":[], "evidence_source":"no typed app-health contract supplied",
        "confidence_limitations":["Application startup and project-controlled scripts were not executed."],
        "failure_detail":None, "read_only":True}
    checks["application_health"] = app_health
    result = {
        "env_configured": None,
        "dependencies_installed": (all(checks[key]["status"] == "VERIFIED" for key in ("python_dependencies", "node_dependencies") if checks[key]["status"] != "NOT_APPLICABLE") if has_python or has_node else None),
        "build_successful": checks["python_build"]["status"] == "VERIFIED" if checks["python_build"]["status"] not in ("UNAVAILABLE", "NOT_APPLICABLE") else None,
        "tests_successful": None,
        "executable_exists": any((root / name).is_file() for name in ("app.py", "main.py", "server.js", "index.js", "main.go")),
        "application_launched": None,
        "application_verified": False,
        "checks": checks,
        "details": ["Read-only typed verification ran. Project startup, tests, build scripts and package-manager scripts were not executed."],
        "blockers": ["Application health remains unavailable without a registered independent application-health contract."],
        "success": False,
        "status": "failed" if failed else "incomplete",
    }
    from .outcome import verification_outcome
    result["outcome_contract"] = verification_outcome(None, verified=False,
        method="typed_read_only_matrix", observations=[f"{name}: {check.get('status')}" for name, check in checks.items()],
        error="One or more typed checks failed" if failed else "Application health not independently confirmed")
    result["outcome_contract"]["status"] = "verification_failed" if failed else "verification_unavailable"
    result["outcome_contract"]["verification"]["status"] = "failed" if failed else "unavailable"
    result["outcome_contract"]["verification"]["checks"] = checks
    return result


def to_summary(verif: Dict) -> str:
    lines = []
    for key, check in verif.get("checks", {}).items():
        lines.append(f"{key}: {check.get('status', 'UNAVAILABLE')}")
        for evidence in check.get("evidence", [])[:3]:
            lines.append(f"  evidence: {evidence}")
        if check.get("failure_detail"): lines.append(f"  detail: {check['failure_detail']}")
    for key in ("dependencies_installed", "build_successful", "tests_successful", "application_launched", "application_verified"):
        value = verif.get(key)
        if value is not None: lines.append(f"{key}: {'yes' if value else 'no'}")
    for blocker in verif.get("blockers", []): lines.append(f"Blocker: {blocker}")
    return "\n".join(lines)
