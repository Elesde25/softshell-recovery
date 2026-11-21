"""Repository scanner — discovery and manifest analysis."""
from __future__ import annotations
import os, re, json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional

from .manifests import (
    parse_package_json, parse_requirements, parse_pyproject,
    parse_cargo, parse_go_mod, parse_makefile, parse_dockerfile, parse_dotenv_example
)

SUPPORTED_DETECTORS = {
    "python": ["requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "Pipfile", ".python-version"],
    "node": ["package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", ".nvmrc"],
    "rust": ["Cargo.toml", "Cargo.lock"],
    "go": ["go.mod", "go.sum"],
    "c": ["Makefile", "CMakeLists.txt", "configure", "CMakeCache.txt"],
    "cpp": ["CMakeLists.txt", "Makefile", "conanfile.txt"],
    "java": ["pom.xml", "build.gradle", "build.gradle.kts"],
    "shell": ["*.sh", "Makefile"],
    "docker": ["Dockerfile", "docker-compose.yml", "compose.yml", "compose.yaml", "docker-compose.yaml"],
}

@dataclass
class DetectedProject:
    type: str
    confidence: float
    evidence: List[str]
    manifests: Dict

@dataclass
class ScanResult:
    path: Path
    projects: List[DetectedProject] = field(default_factory=list)
    files_inspected: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    readme: Optional[str] = None
    has_readme: bool = False
    unsupported: bool = False
    mixed: bool = False

    def to_dict(self):
        return {
            "path": str(self.path),
            "projects": [{"type": p.type, "confidence": p.confidence, "evidence": p.evidence, "manifests": p.manifests} for p in self.projects],
            "files_inspected": self.files_inspected,
            "warnings": self.warnings,
            "has_readme": self.has_readme,
            "unsupported": self.unsupported,
            "mixed": self.mixed,
        }

def _find_readme(root: Path) -> Optional[str]:
    for name in ["README.md", "README", "README.rst", "README.txt", "readme.md"]:
        p = root / name
        if p.exists():
            try:
                return p.read_text(encoding="utf-8", errors="replace")[:4000]
            except Exception:
                return None
    return None

def _detect_language(root: Path) -> List[DetectedProject]:
    projects = []
    # Python
    py_evidence = []
    py_manifests = {}
    for fname in ["requirements.txt", "pyproject.toml", "setup.py", "Pipfile"]:
        p = root / fname
        if p.exists():
            py_evidence.append(fname)
            if fname == "requirements.txt":
                py_manifests[fname] = parse_requirements(p)
            elif fname == "pyproject.toml":
                py_manifests[fname] = parse_pyproject(p)
    if root.joinpath(".python-version").exists():
        try:
            py_manifests[".python-version"] = (root / ".python-version").read_text().strip()
            py_evidence.append(".python-version")
        except Exception:
            pass
    if py_evidence:
        conf = 0.9 if len(py_evidence) >= 2 else 0.7
        projects.append(DetectedProject(type="python", confidence=conf, evidence=py_evidence, manifests=py_manifests))

    # Node
    node_evidence = []
    node_manifests = {}
    if (root / "package.json").exists():
        node_evidence.append("package.json")
        node_manifests["package.json"] = parse_package_json(root / "package.json")
        for lock in ["package-lock.json", "yarn.lock", "pnpm-lock.yaml"]:
            if (root / lock).exists():
                node_evidence.append(lock)
        if (root / ".nvmrc").exists():
            try:
                node_manifests[".nvmrc"] = (root / ".nvmrc").read_text().strip()
                node_evidence.append(".nvmrc")
            except Exception:
                pass
        projects.append(DetectedProject(type="node", confidence=0.95, evidence=node_evidence, manifests=node_manifests))
    elif (root / ".nvmrc").exists():
        projects.append(DetectedProject(type="node", confidence=0.5, evidence=[".nvmrc"], manifests={"nvmrc": (root / ".nvmrc").read_text(errors="replace").strip() if (root / ".nvmrc").exists() else None}))

    # Rust
    if (root / "Cargo.toml").exists():
        projects.append(DetectedProject(type="rust", confidence=0.95, evidence=["Cargo.toml"], manifests={"Cargo.toml": parse_cargo(root / "Cargo.toml")}))

    # Go
    if (root / "go.mod").exists():
        projects.append(DetectedProject(type="go", confidence=0.95, evidence=["go.mod"], manifests={"go.mod": parse_go_mod(root / "go.mod")}))

    # Java
    if (root / "pom.xml").exists() or (root / "build.gradle").exists() or (root / "build.gradle.kts").exists():
        ev = []
        if (root / "pom.xml").exists(): ev.append("pom.xml")
        if (root / "build.gradle").exists(): ev.append("build.gradle")
        if (root / "build.gradle.kts").exists(): ev.append("build.gradle.kts")
        projects.append(DetectedProject(type="java", confidence=0.9, evidence=ev, manifests={}))

    # C/C++
    if (root / "CMakeLists.txt").exists():
        projects.append(DetectedProject(type="cpp" if "project(" in (root / "CMakeLists.txt").read_text(errors="replace").lower() else "c", confidence=0.85, evidence=["CMakeLists.txt"], manifests={"CMakeLists.txt": parse_makefile(root / "CMakeLists.txt")} ))
    elif (root / "Makefile").exists() or (root / "makefile").exists():
        mf = root / "Makefile" if (root / "Makefile").exists() else root / "makefile"
        projects.append(DetectedProject(type="c", confidence=0.6, evidence=[mf.name], manifests={mf.name: parse_makefile(mf)}))

    # Docker
    if (root / "Dockerfile").exists() or any((root / f).exists() for f in ["docker-compose.yml", "compose.yml", "compose.yaml", "docker-compose.yaml"]):
        ev = []
        man = {}
        if (root / "Dockerfile").exists():
            ev.append("Dockerfile")
            man["Dockerfile"] = parse_dockerfile(root / "Dockerfile")
        for f in ["docker-compose.yml", "compose.yml", "compose.yaml", "docker-compose.yaml"]:
            if (root / f).exists():
                ev.append(f)
        projects.append(DetectedProject(type="docker", confidence=0.8, evidence=ev, manifests=man))

    # Shell
    sh_files = list(root.glob("*.sh"))
    if sh_files and not projects:
        projects.append(DetectedProject(type="shell", confidence=0.5, evidence=[p.name for p in sh_files[:3]], manifests={}))

    return projects

def scan(project_path: str | Path) -> ScanResult:
    root = Path(project_path).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Project path not found: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")

    files_inspected = []
    for p in root.iterdir():
        if p.is_file():
            files_inspected.append(p.name)
    # also check hidden
    for name in [".python-version", ".nvmrc", ".env.example"]:
        if (root / name).exists() and name not in files_inspected:
            files_inspected.append(name)

    projects = _detect_language(root)
    
    warnings = []
    readme = _find_readme(root)
    has_readme = readme is not None

    # Check for malicious patterns in README/install scripts (security)
    if readme:
        malicious_markers = [
            r"curl\s+[^|]*\|\s*bash",
            r"wget\s+[^|]*\|\s*sh",
            r"rm\s+-rf\s+/(?:\s|$)",
            r"mkfs\.",
            r":\(\)\{\s*:\|\:&\s*;\s*\}\;:",  # fork bomb
        ]
        for pat in malicious_markers:
            if re.search(pat, readme, re.IGNORECASE):
                warnings.append(f"Potential unsafe instruction in README matches pattern: {pat}")

    # Check install scripts
    for script in ["install.sh", "setup.sh", "build.sh"]:
        sp = root / script
        if sp.exists():
            try:
                content = sp.read_text(errors="replace")
                if "curl" in content and "| bash" in content:
                    warnings.append(f"Unsafe pattern in {script}: curl | bash")
                if "rm -rf /" in content:
                    warnings.append(f"Destructive command in {script}: rm -rf /")
            except Exception:
                pass

    # .env.example check
    if (root / ".env.example").exists():
        warnings.append("Missing environment configuration: .env.example present but .env missing — will need generation")

    unsupported = len(projects) == 0
    if unsupported:
        warnings.append("Unsupported project type: no recognized manifests found")

    mixed = len(projects) > 1

    return ScanResult(
        path=root,
        projects=projects,
        files_inspected=files_inspected,
        warnings=warnings,
        readme=readme,
        has_readme=has_readme,
        unsupported=unsupported,
        mixed=mixed,
    )
