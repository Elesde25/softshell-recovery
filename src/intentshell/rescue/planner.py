"""Recovery planner — structured plan before changes."""
from __future__ import annotations
import os, json, re
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional

from .scanner import ScanResult
from .inspector import EnvReport
from .analyzer import Issue

@dataclass
class PlanStep:
    id: int
    title: str
    problem: str
    evidence: str
    operation: str
    privileges: str  # user, sudo, none
    risk: str  # SAFE, LOW, MEDIUM, HIGH, DESTRUCTIVE
    expected_outcome: str
    verification: str
    rollback: str

    def to_dict(self):
        return asdict(self)

@dataclass
class RecoveryPlan:
    repo_path: str
    repo_name: str
    problems: List[str]
    steps: List[PlanStep]
    warnings: List[str]
    estimated_time: str = "2-5 minutes"

    def to_dict(self):
        return {
            "repo_path": self.repo_path,
            "repo_name": self.repo_name,
            "problems": self.problems,
            "steps": [s.to_dict() for s in self.steps],
            "warnings": self.warnings,
            "estimated_time": self.estimated_time,
        }

    def to_text(self) -> str:
        lines = [f"Repository: {self.repo_name}", "", "Problems detected:"]
        for p in self.problems:
            lines.append(f"- {p}")
        lines.append("")
        lines.append("Proposed recovery:")
        for s in self.steps:
            lines.append(f"{s.id}. {s.title}")
            lines.append(f"   Operation: {s.operation}")
            lines.append(f"   Risk: {s.risk} | Privileges: {s.privileges} | Rollback: {s.rollback}")
        if self.warnings:
            lines.append("")
            lines.append("Warnings:")
            for w in self.warnings:
                lines.append(f"- {w}")
        return "\n".join(lines)

def _risk_for_operation(op: str) -> str:
    op_low = op.lower()
    if "rm -rf" in op_low and ("/" in op_low or "*" in op_low):
        return "DESTRUCTIVE"
    if "sudo" in op_low and "apt install" in op_low:
        return "MEDIUM"
    if "pip install" in op_low or "npm install" in op_low:
        return "MEDIUM"
    if "mkdir" in op_low or "python -m venv" in op_low:
        return "SAFE"
    if "cp .env" in op_low:
        return "SAFE"
    if "kill" in op_low:
        return "HIGH"
    return "LOW"

def plan(scan: ScanResult, env: EnvReport, issues: List[Issue]) -> RecoveryPlan:
    problems = []
    for iss in issues:
        problems.append(iss.message)

    steps: List[PlanStep] = []
    sid = 1

    # Warnings from scan
    warnings = list(scan.warnings)

    # Generate steps based on issues
    has_python = any(p.type == "python" for p in scan.projects)
    has_node = any(p.type == "node" for p in scan.projects)

    # Python version mismatch -> create isolated env with REAL compatible interpreter
    for iss in issues:
        if iss.kind == "version_mismatch" and "Python" in iss.message:
            m = re.search(r"Requires Python ([^;]+)", iss.message)
            req = m.group(1) if m else "required version"
            # Probe for compatible interpreter
            try:
                from .hardening import find_compatible_python
                compat = find_compatible_python(req)
            except Exception:
                compat = None
            if compat:
                op = f"{compat} -m venv {scan.path}/.venv-rescue && {scan.path}/.venv-rescue/bin/pip install --upgrade pip"
                rb = "Remove .venv-rescue directory"
                prob = iss.message
                ev = iss.evidence + f" (found {compat})"
            else:
                # Honest blocker — do not fake venv with wrong interpreter
                op = f"# BLOCKED: No compatible interpreter for {req} found (checked python3.11, python3.12, pyenv). Install via: pyenv install {req} or apt install python3.11-venv"
                rb = "Manual"
                prob = iss.message
                ev = iss.evidence + " — no compatible interpreter available"
                # severity HIGH, needs manual
                steps.append(PlanStep(
                    id=sid, title="Install compatible Python runtime (manual)",
                    problem=prob, evidence=ev,
                    operation=op,
                    privileges="user", risk="HIGH", expected_outcome="Compatible interpreter available", verification=f"{compat or 'python3.11'} --version (when installed)", rollback="Manual"
                ))
                sid += 1
                break
            steps.append(PlanStep(
                id=sid, title="Create an isolated compatible Python environment",
                problem=prob, evidence=ev,
                operation=op,
                privileges="user", risk="SAFE", expected_outcome="Isolated venv with compatible Python", verification="Check .venv-rescue/bin/python --version", rollback=rb
            ))
            sid += 1
            break

    # Missing Python dependencies
    for iss in issues:
        if iss.kind == "missing_dependency" and "Python" in iss.message:
            op = f"pip install -r {scan.path}/requirements.txt"
            if has_python and any(s.title.startswith("Create an isolated") for s in steps):
                op = f"source {scan.path}/.venv-rescue/bin/activate && pip install -r {scan.path}/requirements.txt"
            steps.append(PlanStep(
                id=sid, title="Install Python dependencies into isolated environment",
                problem=iss.message, evidence=iss.evidence,
                operation=op, privileges="user", risk=_risk_for_operation(op), expected_outcome="Dependencies installed", verification="pip check && pip freeze", rollback="Remove .venv-rescue directory (rm -rf .venv-rescue)"
            ))
            sid += 1
            break
        if iss.kind == "missing_dependency" and "Node" in iss.message:
            # Determine PM from lockfile
            pm = "npm install"
            if (scan.path / "yarn.lock").exists():
                pm = "yarn install"
            elif (scan.path / "pnpm-lock.yaml").exists():
                pm = "pnpm install"
            steps.append(PlanStep(
                id=sid, title="Install Node dependencies (prefer lockfile)",
                problem=iss.message, evidence=iss.evidence,
                operation=f"cd {scan.path} && {pm}",
                privileges="user", risk=_risk_for_operation(pm), expected_outcome="node_modules installed", verification="ls node_modules | head", rollback="rm -rf node_modules"
            ))
            sid += 1

    # Missing config
    for iss in issues:
        if iss.kind == "missing_config":
            steps.append(PlanStep(
                id=sid, title="Generate configuration template",
                problem=iss.message, evidence=iss.evidence,
                operation=f"cp {scan.path}/.env.example {scan.path}/.env  # then edit required values",
                privileges="user", risk="SAFE", expected_outcome=".env created", verification="ls -la .env", rollback="rm .env"
            ))
            sid += 1

    # Port conflict
    for iss in issues:
        if iss.kind == "port_conflict":
            port = re.search(r"Port (\d+)", iss.message).group(1) if re.search(r"Port (\d+)", iss.message) else "unknown"
            steps.append(PlanStep(
                id=sid, title="Resolve the port conflict through application configuration",
                problem=iss.message, evidence=iss.evidence,
                operation=f"# Option A: change app config to use different port, or Option B: kill conflicting process on port {port} (requires approval)",
                privileges="user", risk="MEDIUM", expected_outcome="Port freed or reconfigured", verification=f"ss -tlnp | grep {port} (should be empty) or check config", rollback="Restore original port config"
            ))
            sid += 1

    # Missing compiler
    for iss in issues:
        if iss.kind == "missing_compiler":
            steps.append(PlanStep(
                id=sid, title="Install required compiler toolchain",
                problem=iss.message, evidence=iss.evidence,
                operation="sudo apt update && sudo apt install -y build-essential  # or clang, rustc, golang as needed",
                privileges="sudo", risk="MEDIUM", expected_outcome="Compiler available", verification="gcc --version / rustc --version", rollback="apt remove (manual)"
            ))
            sid += 1

    # Broken build
    for iss in issues:
        if iss.kind == "broken_build":
            steps.append(PlanStep(
                id=sid, title="Build and test the application",
                problem=iss.message, evidence=iss.evidence,
                operation=f"cd {scan.path} && make  # or npm run build / cargo build as appropriate",
                privileges="user", risk="LOW", expected_outcome="Build completes", verification="Check exit code and build artifacts", rollback="make clean"
            ))
            sid += 1

    # If no specific issue but general
    if not steps and not issues:
        steps.append(PlanStep(
            id=1, title="Attempt a verified launch",
            problem="No specific issues detected, try launch",
            evidence="Scan found no blocking issues",
            operation=f"cd {scan.path} && ./run.sh  # or appropriate launch command",
            privileges="user", risk="LOW", expected_outcome="Application starts", verification="Check process and port", rollback="Kill process"
        ))
    elif not steps and issues:
        # fallback: generic
        for iss in issues:
            if iss.kind not in ["security", "unsupported"]:
                steps.append(PlanStep(
                    id=sid, title=f"Address: {iss.message[:50]}",
                    problem=iss.message, evidence=iss.evidence,
                    operation="# Manual review required",
                    privileges="user", risk="MEDIUM", expected_outcome="Issue resolved", verification="Re-scan", rollback="Manual"
                ))
                sid += 1

    # Security warnings: never auto-fix, require explicit approval
    for iss in issues:
        if iss.kind == "security":
            warnings.append(f"Security review required: {iss.message} — will not execute automatically")

    repo_name = scan.path.name or str(scan.path)

    return RecoveryPlan(
        repo_path=str(scan.path),
        repo_name=repo_name,
        problems=problems or ["No problems detected — ready to attempt launch"],
        steps=steps,
        warnings=warnings,
    )
