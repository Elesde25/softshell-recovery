"""Capability-gated, bounded, read-only resource probes for recovery review."""
from __future__ import annotations
import json, os, shutil, subprocess
from pathlib import Path
from typing import Any


def _within(path: Path, root: Path) -> bool:
    try: return path.resolve(strict=False) == root.resolve() or root.resolve() in path.resolve(strict=False).parents
    except OSError: return False


def inspect_resource(project_root: str | Path, operation: str, expected_outcome: str = "",
                     *, plan_id: str | None = None, step_id: int | None = None) -> list[dict[str, Any]]:
    """Return independent evidence; unknown forms remain explicitly unverifiable."""
    root = Path(project_root).resolve()
    text = f"{operation} {expected_outcome}".lower()
    results = []

    def local_resource(name: str, path: Path, kind: str):
        item = {"resource": str(path), "kind": kind, "status": "unverifiable", "evidence": [],
                "confidence": "limited", "read_only": True, "ownership_proven": False}
        if not _within(path, root):
            item.update(status="outside_project", evidence=["Resolved path escapes selected project; not inspected."], confidence="high")
            results.append(item); return
        if path.is_symlink():
            try:
                resolved = path.resolve(strict=True)
                if not _within(resolved, root):
                    item.update(status="outside_project", evidence=["Symlink target escapes selected project; target not inspected."], confidence="high")
                    results.append(item); return
                item["evidence"].append(f"Symlink resolves within project to {resolved}.")
            except OSError:
                item.update(status="inaccessible", evidence=["Symlink target is missing or inaccessible."])
                results.append(item); return
        try:
            if not path.exists():
                item.update(status="missing", evidence=["Expected project-local resource is absent."], confidence="high")
                results.append(item); return
            if kind == "python_venv":
                cfg = path / "pyvenv.cfg"
                candidates = [path / "bin" / "python", path / "bin" / "python3", path / "Scripts" / "python.exe"]
                if cfg.is_file() and any(candidate.exists() for candidate in candidates):
                    # Read only the config, never execute interpreter or read site-packages.
                    content = cfg.read_text(encoding="utf-8", errors="replace")[:2048]
                    item.update(status="structurally_present", evidence=["pyvenv.cfg readable", "interpreter path exists", content.strip()[:300]], confidence="medium")
                else:
                    item.update(status="changed", evidence=["Directory exists but required virtual-environment structure is incomplete."], confidence="high")
            elif kind == "node_dependencies":
                package = root / "package.json"
                lock = any((root / filename).is_file() for filename in ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml"))
                marker = path / ".package-lock.json"
                if package.is_file() and path.is_dir():
                    evidence = ["package.json readable", "node_modules directory exists"]
                    try:
                        data = json.loads(package.read_text(encoding="utf-8"))
                        deps = set((data.get("dependencies") or {})) | set((data.get("devDependencies") or {}))
                        missing = sorted(name for name in deps if not (path / name).exists())[:20]
                        evidence.append(f"declared dependencies: {len(deps)}; missing top-level directories: {missing}")
                        if missing: item.update(status="changed", evidence=evidence, confidence="medium")
                        elif lock and marker.is_file(): item.update(status="structurally_present", evidence=evidence + ["npm hidden lockfile exists"], confidence="medium")
                        else: item.update(status="unverifiable", evidence=evidence + ["Lockfile/install consistency cannot be confirmed without package-manager verification."], confidence="limited")
                    except Exception as exc:
                        item.update(status="inaccessible", evidence=[f"package.json could not be parsed: {type(exc).__name__}"], confidence="high")
                else: item.update(status="changed", evidence=["node_modules or package.json is missing/inaccessible."], confidence="high")
            elif kind == "project_file":
                if path.is_file() and os.access(path, os.R_OK):
                    item.update(status="present_unverified", evidence=["File exists and is readable; content-specific correctness not established."], confidence="limited")
                elif path.exists(): item.update(status="inaccessible", evidence=["Resource exists but is not a readable regular file."], confidence="high")
                else: item.update(status="missing", evidence=["Expected file is absent."], confidence="high")
            elif kind == "build_artifact":
                if path.is_dir():
                    try:
                        children = list(path.iterdir())[:100]
                        item.update(status="present_unverified" if children else "changed",
                            evidence=[f"Build output directory has {len(children)} sampled entries; artifacts are not independently validated."], confidence="limited")
                    except OSError as exc: item.update(status="inaccessible", evidence=[str(exc)], confidence="high")
                elif path.is_file(): item.update(status="present_unverified", evidence=["Build output file exists; correctness not validated."], confidence="limited")
                else: item.update(status="missing", evidence=["Expected build output is absent."], confidence="high")
            results.append(item)
        except PermissionError:
            item.update(status="inaccessible", evidence=["Permission denied while inspecting resource."], confidence="high")
            results.append(item)
        except OSError as exc:
            item.update(status="inaccessible", evidence=[f"{type(exc).__name__}: {exc}"], confidence="high")
            results.append(item)

    # Known resource types only; derive only fixed project-local paths, never shell-evaluate plan strings.
    if ".venv-rescue" in text or "virtual environment" in text or "venv" in text:
        local_resource(".venv-rescue", root / ".venv-rescue", "python_venv")
    if "node_modules" in text or "npm install" in text or "yarn install" in text or "pnpm install" in text:
        local_resource("node_modules", root / "node_modules", "node_dependencies")
    if any(token in text for token in ("dist/", "build/", "target/", "build artifact")):
        name = next((name for name in ("dist", "build", "target") if name in text), "dist")
        local_resource(name, root / name, "build_artifact")
    if ".env" in text and ("create" in text or "copy" in text or "missing" in text):
        local_resource(".env", root / ".env", "project_file")

    if "git" in text or "working tree" in text:
        item = {"resource": str(root), "kind": "git_worktree", "status": "unverifiable", "evidence": [],
                "confidence": "limited", "read_only": True, "ownership_proven": False}
        git = shutil.which("git")
        if not git: item.update(status="unsupported", evidence=["git executable unavailable"])
        else:
            try:
                env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
                proc = subprocess.run([git, "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
                    capture_output=True, text=True, timeout=3, env=env)
                if proc.returncode: item.update(status="unverifiable", evidence=[(proc.stderr or "git status failed")[:300]])
                else:
                    lines = [line for line in proc.stdout.splitlines() if line.strip()]
                    expected_clean = "clean" in expected_outcome.lower() or "committed" in expected_outcome.lower()
                    status = "confirmed" if expected_clean and not lines else "changed" if lines else "observed_clean_expectation_unspecified"
                    item.update(status=status, evidence=[f"git status returned {len(lines)} tracked change(s).", *lines[:20]], confidence="high" if expected_clean else "limited")
            except subprocess.TimeoutExpired: item.update(status="unverifiable", evidence=["git status exceeded 3 second limit"])
            except OSError as exc: item.update(status="inaccessible", evidence=[str(exc)])
        results.append(item)

    if "systemctl" in text or "service " in text or "process " in text:
        item = {"resource": "service/process requested by plan", "kind": "process_service", "status": "unverifiable",
                "evidence": [], "confidence": "limited", "read_only": True, "ownership_proven": False}
        if shutil.which("systemctl") and "systemctl" in text:
            item["status"] = "unsupported"
            item["evidence"] = ["Service name extraction is not a safe supported capability; no service command was run."]
        else:
            item.update(status="unsupported", evidence=["No bounded, plan-independent process/service identity is available; no process was signaled."])
        results.append(item)

    if not results:
        results.append({"resource": None, "kind": "unknown", "status": "unverifiable",
            "evidence": ["No explicit safe probe is registered for this operation type."],
            "confidence": "none", "read_only": True, "ownership_proven": False})
    return results
