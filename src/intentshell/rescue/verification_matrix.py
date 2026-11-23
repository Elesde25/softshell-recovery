"""Typed, bounded repair-verification contracts and non-mutating probes."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import ast, configparser, hashlib, json, os, re, shutil, subprocess, sys, tomllib
from email.parser import Parser
from typing import Any, Callable
from datetime import datetime, timezone

VERIFIED, FAILED, UNAVAILABLE, SKIPPED, NOT_APPLICABLE = "VERIFIED", "FAILED", "UNAVAILABLE", "SKIPPED", "NOT_APPLICABLE"

@dataclass(frozen=True)
class VerificationContract:
    category: str
    version: int
    expected_post_repair_state: str
    safe_method: str
    required_evidence: tuple[str, ...]
    limitations: tuple[str, ...]
    failure_conditions: tuple[str, ...]
    unsupported_conditions: tuple[str, ...]

CONTRACTS = {
 "python_venv": VerificationContract("python_venv",1,"An executable isolated interpreter starts and reports supported version.","Run trusted interpreter binary with -I -S and fixed inline probe; only if target resolves to same trusted system binary.",("return code","reported Python version","pyvenv.cfg"),("site packages and project imports are not loaded", "copied/custom interpreter binaries are not executed"),("interpreter missing, not executable, or probe fails",),("target interpreter is not same-file as trusted host Python",)),
 "python_dependencies": VerificationContract("python_dependencies",1,"Declared supported requirements have matching installed distribution metadata.","Parse requirements and dist-info/METADATA as data; execute no package code.",("requirement declarations","installed distribution name/version"),("environment markers and complex PEP 508 forms may be unavailable", "metadata presence does not prove import/runtime health"),("required distribution missing or supported version constraint mismatches",),("unsupported constraints, missing readable environment metadata",)),
 "node_dependencies": VerificationContract("node_dependencies",1,"Direct package declarations, lockfile versions, and installed package metadata agree.","Parse package.json, package-lock.json, and installed package.json as data.",("direct dependency name/version","lockfile package version","installed package version"),("peer/deep dependency behavior is not exercised", "no npm scripts run"),("missing package, malformed metadata, or versions disagree",),("non-npm lockfile or unsupported range cannot be resolved safely",)),
 "python_build": VerificationContract("python_build",1,"Project Python source parses and compiles to code objects without execution.","Bounded source read and ast.parse/compile; no bytecode files written.",("checked file list","syntax result"),("does not execute build backend or validate native extensions",),("syntax error, unreadable source, or file/byte budget exceeded",),("non-Python/custom build systems",)),
 "executable_permission": VerificationContract("executable_permission",1,"The project-local target has executable mode and is not an escaping symlink.","lstat/stat mode and project-boundary check.",("resource path","mode bits","resolved path"),("does not prove executable behavior",),("missing target or executable bit absent",),("resource path absent/ambiguous/outside project",)),
 "project_file": VerificationContract("project_file",1,"Explicit digest or structural expectation matches the project-local file.","Read bounded file bytes and compare supplied SHA-256; no shell or secret printing.",("path","expected digest","observed digest"),("digest proves exact bytes only",),("missing, unreadable, or digest mismatch",),("no explicit digest/expected state",)),
 "configuration": VerificationContract("configuration",1,"Configuration parses according to its declared JSON/TOML/INI format.","Parse bounded config data; redact all values from evidence.",("path","format","parse result"),("syntactic validity does not prove semantic correctness", "secret values are never returned"),("parse error or inaccessible file",),("unknown format or untrusted schema")),
 "git_worktree": VerificationContract("git_worktree",1,"Read-only worktree state matches explicit expected clean/dirty condition.","Fixed git status argv with optional locks disabled.",("porcelain status lines","expected state"),("does not establish remote synchronization or commit authorship",),("status differs from explicit expected condition",),("git unavailable or not a repository",)),
}


def _result(contract: VerificationContract, status: str, expected: str, actual: Any,
            evidence: list[dict] | None = None, *, limitation: list[str] | None = None,
            failure: str | None = None, source: str | None = None) -> dict:
    return {"type": contract.category, "version": contract.version, "status": status,
        "expected": expected, "actual": actual, "evidence": evidence or [],
        "evidence_source": source or contract.safe_method,
        "confidence_limitations": limitation if limitation is not None else list(contract.limitations),
        "failure_detail": failure, "read_only": True,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _root_and_path(project: str | Path, resource: str | Path):
    root = Path(project).resolve()
    candidate = Path(resource)
    path = (root / candidate).resolve(strict=False) if not candidate.is_absolute() else candidate.resolve(strict=False)
    if path != root and root not in path.parents: return root, path, False
    return root, path, True


def verify_repair(project: str | Path, category: str, *, resource: str | Path | None = None,
                  expected: str | None = None, expected_sha256: str | None = None,
                  timeout: float = 3.0) -> dict:
    """Verify one typed repair without executing project-controlled scripts."""
    contract = CONTRACTS.get(category)
    if contract is None:
        return {"type":category,"version":1,"status":UNAVAILABLE,"expected":expected,
                "actual":None,"evidence":[],"evidence_source":"unsupported contract",
                "confidence_limitations":["No typed verification contract registered."],
                "failure_detail":None,"read_only":True}
    root = Path(project).resolve()
    expected_state = expected or contract.expected_post_repair_state
    try:
        if category == "python_venv":
            path = root / (str(resource) if resource else ".venv-rescue")
            if not path.is_dir() or path.is_symlink() and not _inside(path.resolve(), root):
                return _result(contract, FAILED, expected_state, "environment directory absent or escaping symlink", failure="Expected project-local venv directory missing/unsafe")
            cfg = path / "pyvenv.cfg"
            candidates = [path / "bin/python", path / "bin/python3", path / "Scripts/python.exe"]
            if not _safe_local(cfg, root): return _result(contract, FAILED, expected_state, str(cfg), failure="Environment config symlink escapes project")
            interpreter = next((candidate for candidate in candidates if candidate.is_file() and os.access(candidate, os.X_OK)), None)
            if not cfg.is_file() or interpreter is None:
                return _result(contract, FAILED, expected_state, "venv structure incomplete", failure="pyvenv.cfg or executable interpreter missing")
            if cfg.stat().st_size > 65536:
                return _result(contract, UNAVAILABLE, expected_state, "pyvenv.cfg exceeds size limit", failure="Environment config exceeds 64 KiB")
            cfg_text = cfg.read_text(encoding="utf-8", errors="replace")
            if not re.search(r"(?im)^\s*home\s*=\s*.+$", cfg_text):
                return _result(contract, FAILED, expected_state, "pyvenv.cfg missing home field", failure="Environment config is incomplete")
            trusted = {Path(sys.executable).resolve()}
            for name in ("python3", "python"):
                executable = shutil.which(name)
                if executable: trusted.add(Path(executable).resolve())
            try:
                same = any(os.path.samefile(interpreter, candidate) for candidate in trusted if candidate.exists())
            except OSError: same = False
            if not same:
                return _result(contract, UNAVAILABLE, expected_state, "interpreter is not a trusted same-file host Python",
                    [{"path":str(interpreter),"exists":True,"executable":True}], limitation=["Custom/project interpreter was not run; existence is not usability proof."])
            probe = subprocess.run([str(interpreter), "-I", "-S", "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
                cwd=root, capture_output=True, text=True, timeout=max(0.1,min(timeout,5.0)), shell=False,
                env={"PATH":os.environ.get("PATH",""),"PYTHONNOUSERSITE":"1"})
            ok = probe.returncode == 0 and bool(re.fullmatch(r"\d+\.\d+\n?", probe.stdout))
            return _result(contract, VERIFIED if ok else FAILED, expected_state,
                {"returncode":probe.returncode,"python_version":probe.stdout.strip()},
                [{"source":"trusted interpreter -I -S fixed probe","stderr":probe.stderr[:300]}],
                failure=None if ok else (probe.stderr[:300] or "Trusted interpreter probe failed"))

        if category == "python_dependencies":
            venv = root / (str(resource) if resource else ".venv-rescue")
            if not venv.is_dir(): return _result(contract, FAILED, expected_state, "venv missing", failure="No project environment to inspect")
            req_file = root / "requirements.txt"
            if req_file.is_symlink() and not _safe_local(req_file, root): return _result(contract, FAILED, expected_state, "requirements symlink escapes project", failure="Dependency manifest symlink escapes project")
            if not req_file.is_file(): return _result(contract, UNAVAILABLE, expected_state, "requirements.txt missing", failure="Declared dependency source unavailable")
            if req_file.stat().st_size > 2*1024*1024: return _result(contract, UNAVAILABLE, expected_state, None, failure="requirements.txt exceeds 2 MiB safety limit")
            requirements = []
            for raw in req_file.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw.split("#",1)[0].strip()
                if not line or line.startswith(("-", "--")): continue
                match = re.fullmatch(r"([A-Za-z0-9_.-]+)\s*(?:(==|>=|<=|>|<|~=)\s*([A-Za-z0-9_.+-]+))?", line)
                if not match: return _result(contract, UNAVAILABLE, expected_state, {"unsupported_requirement":line[:120]}, failure="Requirement syntax/marker unsupported by safe metadata checker")
                requirements.append((match.group(1).lower().replace("_","-").replace(".","-"),match.group(2),match.group(3)))
            metadata_dirs = list(venv.glob("lib/python*/site-packages/*.dist-info/METADATA")) + list(venv.glob("Lib/site-packages/*.dist-info/METADATA"))
            installed = {}
            from email.parser import Parser
            for meta in metadata_dirs[:500]:
                if not _safe_local(meta, root): continue
                try:
                    parsed=Parser().parsestr(meta.read_text(encoding="utf-8",errors="replace")[:65536])
                    installed[str(parsed.get("Name", "")).lower().replace("_","-").replace(".","-")] = str(parsed.get("Version", ""))
                except OSError: continue
            observations=[]; failures=[]
            def ver_tuple(s):
                nums=re.findall(r"\d+",s or "")
                return tuple(int(x) for x in nums[:6])
            for name,operator,want in requirements:
                got=installed.get(name)
                observations.append({"name":name,"required":(operator or "any")+(want or ""),"installed":got})
                if got is None: failures.append(f"{name} missing")
                elif operator and want:
                    a,b=ver_tuple(got),ver_tuple(want)
                    if not a or not b: return _result(contract,UNAVAILABLE,expected_state,observations,failure="Version form unsupported")
                    matched={"==":a==b,">=":a>=b,"<=":a<=b,">":a>b,"<":a<b,"~=":a>=b}.get(operator)
                    if matched is None: return _result(contract,UNAVAILABLE,expected_state,observations,failure="Version operator unsupported")
                    if not matched: failures.append(f"{name} version {got} does not satisfy {operator}{want}")
            return _result(contract, FAILED if failures else VERIFIED, expected_state, observations,
                [{"requirements_file":str(req_file),"metadata_entries_checked":len(installed)}],
                failure="; ".join(failures) if failures else None)

        if category == "node_dependencies":
            package_file=root/"package.json"; lock_file=root/"package-lock.json"; modules=root/"node_modules"
            if not _safe_local(package_file, root) or not _safe_local(lock_file, root):
                return _result(contract, FAILED, expected_state, "manifest symlink escapes project", failure="Package metadata symlink escapes project")
            if not package_file.is_file() or not lock_file.is_file(): return _result(contract,UNAVAILABLE,expected_state,"package.json/package-lock.json unavailable",failure="Only npm lockfile verification is supported")
            if package_file.stat().st_size > 5*1024*1024 or lock_file.stat().st_size > 20*1024*1024:
                return _result(contract,UNAVAILABLE,expected_state,"manifest exceeds size budget",failure="package manifest/lockfile exceeds bounded read limit")
            package=json.loads(package_file.read_text(encoding="utf-8")); lock=json.loads(lock_file.read_text(encoding="utf-8"))
            declared={**(package.get("dependencies") or {}), **(package.get("devDependencies") or {})}
            if len(declared)>1000: return _result(contract,UNAVAILABLE,expected_state,{"dependencies":len(declared)},failure="Declared dependency count exceeds 1000")
            lock_packages=lock.get("packages")
            if not isinstance(lock_packages,dict): return _result(contract,UNAVAILABLE,expected_state,"legacy lockfile format",failure="Only package-lock v2/v3 package maps are supported")
            observations=[]; failures=[]
            for name, want in sorted(declared.items()):
                lock_entry=lock_packages.get(f"node_modules/{name}")
                installed_file=modules/name/"package.json"
                if not _safe_local(installed_file, root):
                    failures.append(f"{name} installed package resolves outside project")
                    observations.append({"name":name,"declared":want,"locked":(lock_entry or {}).get("version") if isinstance(lock_entry,dict) else None,"installed":None})
                    continue
                actual=None
                if installed_file.is_file():
                    installed=json.loads(installed_file.read_text(encoding="utf-8")); actual=installed.get("version")
                locked=(lock_entry or {}).get("version") if isinstance(lock_entry,dict) else None
                observations.append({"name":name,"declared":want,"locked":locked,"installed":actual})
                if not installed_file.is_file() or not lock_entry or not actual: failures.append(f"{name} missing from installed tree or lockfile")
                elif str(actual)!=str(locked): failures.append(f"{name} installed version {actual} differs from lock {locked}")
                elif str(want).startswith(("^","~")):
                    requested = str(want)[1:]
                    expected_parts = tuple(int(part) for part in requested.split(".") if part.isdigit())
                    actual_parts = tuple(int(part) for part in str(actual).split(".") if part.isdigit())
                    if len(expected_parts) < 2 or len(actual_parts) < 2:
                        return _result(contract, UNAVAILABLE, expected_state, observations, failure=f"Unsupported semver range for {name}")
                    if str(want).startswith("~"):
                        same_compat = actual_parts[:2] == expected_parts[:2]
                    elif expected_parts[0] > 0:
                        same_compat = actual_parts[0] == expected_parts[0]
                    elif len(expected_parts) > 1 and expected_parts[1] > 0:
                        same_compat = actual_parts[:2] == expected_parts[:2]
                    else:
                        same_compat = actual_parts[:3] == expected_parts[:3]
                    if not same_compat: failures.append(f"{name} version {actual} is outside declared range {want}")
                elif re.fullmatch(r"\d+(?:\.\d+){0,2}",str(want)) and str(want)!=str(actual): failures.append(f"{name} version differs from exact declaration")
                elif not re.fullmatch(r"\d+(?:\.\d+){0,2}",str(want)):
                    return _result(contract, UNAVAILABLE, expected_state, observations, failure=f"Unsupported semver range for {name}")
            return _result(contract,FAILED if failures else VERIFIED,expected_state,observations,
                [{"lockfile":str(lock_file),"package_manifest":str(package_file)}],failure="; ".join(failures) if failures else None)

        if category == "python_build":
            files=sorted(root.rglob("*.py"))
            files=[p for p in files if not any(part in {".git",".venv","venv","node_modules",".venv-rescue"} for part in p.relative_to(root).parts)]
            if len(files)>500: return _result(contract,UNAVAILABLE,expected_state,{"files":len(files)},failure="Source file count exceeds 500-file safety budget")
            observations=[]; total=0; failures=[]
            for file in files:
                if not _safe_local(file, root):
                    failures.append(f"{file.relative_to(root)}: symlink escapes project")
                    continue
                try:
                    raw=file.read_bytes(); total+=len(raw)
                    if total>50*1024*1024: return _result(contract,UNAVAILABLE,expected_state,{"bytes":total},failure="Source byte budget exceeded")
                    ast.parse(raw,filename=str(file)); compile(raw,str(file),"exec")
                    observations.append({"path":str(file.relative_to(root)),"syntax":"valid"})
                except (SyntaxError,UnicodeDecodeError) as exc: failures.append(f"{file.relative_to(root)}: {exc}")
                except OSError as exc: return _result(contract,UNAVAILABLE,expected_state,{"path":str(file)},failure=str(exc))
            return _result(contract,FAILED if failures else VERIFIED,expected_state,{"files_checked":len(observations),"errors":failures},
                observations,failure="; ".join(failures[:10]) if failures else None)

        if category in ("executable_permission","project_file","configuration"):
            if not resource: return _result(contract,UNAVAILABLE,expected_state,None,failure="Explicit project-local resource path required")
            root,path,inside=_root_and_path(root,resource)
            if not inside: return _result(contract,FAILED,expected_state,str(path),failure="Resource path escapes project")
            if path.is_symlink() and not _inside(path.resolve(),root): return _result(contract,FAILED,expected_state,str(path),failure="Symlink escapes project")
            if category=="executable_permission":
                if not path.is_file(): return _result(contract,FAILED,expected_state,"missing/non-file",failure="Expected executable file missing")
                mode=path.stat().st_mode
                ok=bool(mode & 0o111)
                return _result(contract,VERIFIED if ok else FAILED,expected_state,{"mode":oct(mode & 0o777),"executable":ok},[{"path":str(path)}],failure=None if ok else "Executable permission bits are absent")
            if category=="project_file":
                if not expected_sha256: return _result(contract,UNAVAILABLE,expected_state,None,failure="Expected SHA-256 is required for content verification")
                if path.stat().st_size > 32*1024*1024: return _result(contract,UNAVAILABLE,expected_state,{"bytes":path.stat().st_size},failure="File exceeds 32 MiB verification limit")
                digest=hashlib.sha256(path.read_bytes()).hexdigest()
                ok=digest.lower()==expected_sha256.lower()
                return _result(contract,VERIFIED if ok else FAILED,expected_state,{"sha256":digest},[{"path":str(path)}],failure=None if ok else "Content digest mismatch")
            suffix=path.suffix.lower()
            raw=path.read_bytes()
            if len(raw)>2*1024*1024: return _result(contract,UNAVAILABLE,expected_state,{"bytes":len(raw)},failure="Config exceeds 2 MiB budget")
            try:
                if suffix==".json": json.loads(raw)
                elif suffix==".toml": tomllib.loads(raw.decode("utf-8"))
                elif suffix in (".ini",".cfg"): configparser.ConfigParser().read_string(raw.decode("utf-8"))
                else: return _result(contract,UNAVAILABLE,expected_state,{"format":suffix},failure="Unknown config format; values not displayed")
            except Exception as exc:
                return _result(contract,FAILED,expected_state,{"parse":"invalid","format":suffix},
                    [{"path":str(path),"values_redacted":True}],failure=f"Configuration parse error ({type(exc).__name__}); values redacted")
            return _result(contract,VERIFIED,expected_state,{"parse":"valid","format":suffix},[{"path":str(path),"values_redacted":True}])

        if category=="git_worktree":
            git=shutil.which("git")
            if not git: return _result(contract,UNAVAILABLE,expected_state,None,failure="git executable unavailable")
            proc=subprocess.run([git,"-C",str(root),"status","--porcelain","--untracked-files=all"],capture_output=True,text=True,timeout=max(.1,min(timeout,5)),shell=False,env={"PATH":os.environ.get("PATH",""),"GIT_OPTIONAL_LOCKS":"0","GIT_TERMINAL_PROMPT":"0"})
            if proc.returncode: return _result(contract,UNAVAILABLE,expected_state,None,failure=(proc.stderr or "not a repository")[:300])
            lines=[line for line in proc.stdout.splitlines() if line.strip()]
            wants_clean=(expected or "").lower() in ("clean","working tree clean")
            status=VERIFIED if wants_clean and not lines else FAILED if wants_clean and lines else UNAVAILABLE
            return _result(contract,status,expected_state,{"changed_paths":lines[:100]},[{"command":"git status --porcelain --untracked-files=all"}],failure="Working tree differs from expected clean state" if status==FAILED else None)
    except subprocess.TimeoutExpired:
        return _result(contract,UNAVAILABLE,expected_state,None,failure="Safe verification probe timed out")
    except PermissionError:
        return _result(contract,UNAVAILABLE,expected_state,None,failure="Permission denied during read-only inspection")
    except Exception as exc:
        return _result(contract,FAILED,expected_state,None,failure=f"{type(exc).__name__}: {str(exc)[:300]}")
    return _result(contract,SKIPPED,expected_state,None,failure="Contract has no implementation")


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _safe_local(path: Path, root: Path) -> bool:
    try:
        return _inside(path.resolve(strict=False), root.resolve())
    except OSError:
        return False
