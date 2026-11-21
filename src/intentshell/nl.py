"""Natural-language command translation (deterministic patterns + AI).

Used by `intent ai "..."` and the `ai` shell function.  Deterministic
patterns run first; the AI layer is consulted only if enabled and no
pattern matches.
"""
from __future__ import annotations

import os
import re

from .context import Context
from .parser import shell_quote
from .risk import Risk
from .rules.base import Correction

__all__ = ["translate", "PATTERNS"]


def _find_deb(ctx: Context) -> str | None:
    debs = [f for f in ctx.cwd_files() if f.lower().endswith(".deb")]
    return debs[0] if len(debs) == 1 else None


def _find_script(ctx: Context) -> str | None:
    scripts = [f for f in ctx.cwd_files()
               if f.lower().endswith((".sh", ".bash", ".py", ".pl", ".rb"))]
    return scripts[0] if len(scripts) == 1 else None


def _port_tool(ctx: Context) -> str:
    if ctx.command_exists("ss"):
        return "ss -tlnp"
    if ctx.command_exists("lsof"):
        return "lsof -i"
    return "fuser"


def _install_deps(ctx: Context) -> tuple[str, str] | None:
    files = set(ctx.cwd_files())
    if "package.json" in files:
        return ("npm install", "Install Node.js dependencies (package.json).")
    if "requirements.txt" in files:
        return ("pip3 install -r requirements.txt",
                "Install Python dependencies (requirements.txt).")
    if "Pipfile" in files:
        return ("pipenv install", "Install Python dependencies (Pipfile).")
    if "pyproject.toml" in files:
        return ("pip3 install -e .", "Install Python project (pyproject.toml).")
    if "Cargo.toml" in files:
        return ("cargo build", "Build the Rust project (Cargo.toml).")
    if "go.mod" in files:
        return ("go mod download", "Download Go module dependencies.")
    if "Gemfile" in files:
        return ("bundle install", "Install Ruby gems (Gemfile).")
    if "composer.json" in files:
        return ("composer install", "Install PHP dependencies (composer.json).")
    return None


# Each pattern: (regex, builder(ctx, match) -> Correction | None)
PATTERNS: list[tuple[re.Pattern, object]] = []


def _pat(regex: str):
    def deco(fn):
        PATTERNS.append((re.compile(regex, re.IGNORECASE), fn))
        return fn
    return deco


@_pat(r"install\s+(that|the|this)?\s*(deb|package|file)\b")
def _nl_install_deb(ctx, m):
    deb = _find_deb(ctx)
    if not deb:
        return None
    return Correction(
        corrected=f"sudo apt install ./{shell_quote(deb)}",
        explanation=f"Installing local package {deb}.",
        confidence=0.9, risk=Risk.MEDIUM, category="package",
        rule_id="nl-install-deb")


@_pat(r"install\s+(\S+\.deb)\b")
def _nl_install_deb_named(ctx, m):
    deb = m.group(1)
    if not ctx.is_file(deb):
        return None
    return Correction(
        corrected=f"sudo apt install ./{shell_quote(deb)}",
        explanation=f"Installing local package {deb}.",
        confidence=0.95, risk=Risk.MEDIUM, category="package",
        rule_id="nl-install-deb")


@_pat(r"(?:find\s+)?(?:what|who|which).{0,20}using port\s+(\d{1,5})\b")
def _nl_port(ctx, m):
    port = m.group(1)
    tool = _port_tool(ctx)
    if tool.startswith("ss"):
        cmd = f"ss -tlnp | grep ':{port}'"
    elif tool.startswith("lsof"):
        cmd = f"lsof -i :{port}"
    else:
        cmd = f"fuser {port}/tcp"
    return Correction(
        corrected=cmd,
        explanation=f"Show what is using port {port}.",
        confidence=0.95, risk=Risk.SAFE, category="diagnostic",
        rule_id="nl-port")


@_pat(r"make\s+(this|the|that)?\s*(script|file)?\s*executable\b")
def _nl_chmod(ctx, m):
    script = _find_script(ctx)
    if not script:
        return None
    return Correction(
        corrected=f"chmod +x {shell_quote(script)}",
        explanation=f"Making {script} executable.",
        confidence=0.9, risk=Risk.LOW, category="permissions",
        rule_id="nl-chmod")


@_pat(r"make\s+(\S+)\s+executable\b")
def _nl_chmod_named(ctx, m):
    name = m.group(1)
    if not ctx.is_file(name):
        return None
    return Correction(
        corrected=f"chmod +x {shell_quote(name)}",
        explanation=f"Making {name} executable.",
        confidence=0.95, risk=Risk.LOW, category="permissions",
        rule_id="nl-chmod")


@_pat(r"extract\s+all\s+zip")
def _nl_extract_zips(ctx, m):
    return Correction(
        corrected='for f in *.zip; do unzip "$f"; done',
        explanation="Extract every ZIP file in this directory.",
        confidence=0.9, risk=Risk.LOW, category="archive",
        rule_id="nl-extract-zips")


@_pat(r"extract\s+(\S+\.(?:zip|tar\.gz|tgz|tar\.bz2|tar\.xz|tar))\b")
def _nl_extract_one(ctx, m):
    name = m.group(1)
    if not ctx.is_file(name):
        return None
    low = name.lower()
    if low.endswith(".zip"):
        cmd = f"unzip {shell_quote(name)}"
    elif low.endswith((".tar.gz", ".tgz")):
        cmd = f"tar -xzf {shell_quote(name)}"
    elif low.endswith((".tar.bz2",)):
        cmd = f"tar -xjf {shell_quote(name)}"
    elif low.endswith((".tar.xz",)):
        cmd = f"tar -xJf {shell_quote(name)}"
    else:
        cmd = f"tar -xf {shell_quote(name)}"
    return Correction(
        corrected=cmd,
        explanation=f"Extracting {name}.",
        confidence=0.95, risk=Risk.LOW, category="archive",
        rule_id="nl-extract-one")


@_pat(r"(?:why|find out why).{0,30}(?:won't|wont|doesn't|doesnt|not)\s+(?:launch|start|run|open|work)")
def _nl_why_launch(ctx, m):
    return Correction(
        corrected=("command -v \"$APP\" 2>/dev/null; ls -l \"$APP\" 2>/dev/null; "
                   "ldd \"$APP\" 2>/dev/null | grep -i 'not found'; "
                   "echo \"---\"; journalctl -n 20 --no-pager 2>/dev/null | tail -5"),
        explanation=("Running read-only diagnostics to find why the "
                     "application will not launch (replace $APP)."),
        confidence=0.6, risk=Risk.SAFE, category="diagnostic",
        rule_id="nl-why-launch")


@_pat(r"(?:root\s+)?partition.{0,15}(?:almost\s+)?full|disk.{0,10}full|out of disk|no space left")
def _nl_disk_full(ctx, m):
    return Correction(
        corrected=("df -h / && echo '--- largest in home ---' && "
                   "du -sh ~/* 2>/dev/null | sort -h | tail -15"),
        explanation="Checking disk usage to find what is full.",
        confidence=0.9, risk=Risk.SAFE, category="diagnostic",
        rule_id="nl-disk-full")


@_pat(r"install\s+(?:the\s+)?dependencies|install\s+deps|set\s+up\s+(?:this\s+)?project")
def _nl_install_deps(ctx, m):
    found = _install_deps(ctx)
    if not found:
        return None
    cmd, expl = found
    return Correction(
        corrected=cmd, explanation=expl, confidence=0.9, risk=Risk.MEDIUM,
        category="dependency", rule_id="nl-install-deps")


@_pat(r"undo\s+(?:the\s+)?last\s+git\s+commit\s+but\s+keep")
def _nl_git_undo(ctx, m):
    if not ctx.git_info()["is_repo"]:
        return None
    return Correction(
        corrected="git reset --soft HEAD~1",
        explanation=("Undo the last commit but keep its changes staged "
                     "(git reset --soft HEAD~1)."),
        confidence=0.9, risk=Risk.MEDIUM, category="git",
        rule_id="nl-git-undo")


@_pat(r"update\s+(?:my\s+)?system|upgrade\s+(?:my\s+)?system")
def _nl_update_system(ctx, m):
    if ctx.package_manager() != "apt":
        return None
    return Correction(
        corrected="sudo apt update && sudo apt upgrade",
        explanation="Update package lists and upgrade installed packages.",
        confidence=0.9, risk=Risk.MEDIUM, category="package",
        rule_id="nl-update-system")


@_pat(r"(?:show|list)\s+(?:me\s+)?(?:disk|directory|folder)\s+usage")
def _nl_disk_usage(ctx, m):
    return Correction(
        corrected="du -sh * 2>/dev/null | sort -h",
        explanation="Show disk usage of items in this directory.",
        confidence=0.9, risk=Risk.SAFE, category="diagnostic",
        rule_id="nl-disk-usage")


@_pat(r"free\s+up\s+(?:disk\s+)?space|clean\s+(?:up\s+)?disk")
def _nl_free_space(ctx, m):
    return Correction(
        corrected=("df -h / && echo '--- caches ---' && "
                   "du -sh ~/.cache 2>/dev/null; "
                   "sudo apt clean 2>/dev/null; echo done"),
        explanation=("Show disk usage and clean the apt cache."),
        confidence=0.7, risk=Risk.LOW, category="diagnostic",
        rule_id="nl-free-space")


@_pat(r"(?:show|find)\s+(?:me\s+)?(?:all\s+)?(?:large|big)\s+files")
def _nl_large_files(ctx, m):
    return Correction(
        corrected="find . -type f -size +100M -exec ls -lh {} \\; 2>/dev/null | head -20",
        explanation="Find files larger than 100 MB in this directory tree.",
        confidence=0.85, risk=Risk.SAFE, category="diagnostic",
        rule_id="nl-large-files")


def translate(text: str, ctx: Context) -> Correction | None:
    """Translate natural language to a command, or None."""
    if not text or not text.strip():
        return None
    for regex, builder in PATTERNS:
        m = regex.search(text)
        if m:
            try:
                result = builder(ctx, m)
            except Exception:
                result = None
            if result is not None:
                return result
    return None
