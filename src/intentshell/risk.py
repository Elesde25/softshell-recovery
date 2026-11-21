"""Risk assessment for commands and corrections.

Every proposed correction (deterministic or AI-generated) is classified
before any autonomy decision is made.  AI output is treated as untrusted:
a model that proposes something destructive can never auto-apply.
"""
from __future__ import annotations

import re
from enum import IntEnum

from .parser import parse

__all__ = ["Risk", "assess_command", "assess_correction_text", "describe_risk"]


class Risk(IntEnum):
    SAFE = 0          # pure syntax/path fix; no side effects beyond intent
    LOW = 1           # minor local change (chmod +x own file, mkdir -p)
    MEDIUM = 2        # installs, config changes, new privilege, network writes
    HIGH = 3          # process termination, file deletion, service changes
    DESTRUCTIVE = 4   # data loss / system damage potential

    def __str__(self):
        return self.name.lower()


_DESTRUCTIVE_PATTERNS = [
    r"\brm\s+.*-[a-z]*r[a-z]*f\s+/(?![\w])",                 # rm -rf /
    r"\brm\s+.*-[a-z]*r[a-z]*f\s+~(?![\w])",                 # rm -rf ~
    r"\brm\s+.*-[a-z]*r[a-z]*f\s+/\*",                       # rm -rf /*
    r"\brm\s+.*-[a-z]*r[a-z]*f\s+\.\s*$",                    # rm -rf .
    r"\brm\s+(-[a-z]*\s+)*/(?![\w])",                        # rm /
    r"\brm\s+(-[a-z]*\s+)*~(?![\w])",                        # rm ~
    r"\bmkfs(\.\w+)?\b",
    r"\bdd\b.*\bof=/dev/",
    r"\bshutdown\b", r"\breboot\b", r"\bhalt\b", r"\bpoweroff\b",
    r"\binit\s+[06]\b",
    r":\(\)\s*\{.*:\|:&.*\};:",                              # fork bomb
    r">\s*/dev/(sd|nvme|hd|vd|xvd)",
    r"\b(fdisk|parted|sgdisk)\b.*(/dev/|disk)",
    r"\b(lvremove|vgremove|pvremove)\b",
    r"\bchmod\s+.*-R\s+/(?![\w])",
    r"\bchown\s+.*-R\s+/(?![\w])",
    r"\btruncate\s+-s\s*0\s+/dev/",
    r"\bshred\b.*(/dev/|\s/)",
    r"\bkill\s+-9\s+-1\b",
    r"\bkillall\b.*(-9|-KILL)",
    r"\bpkill\s+-9\b",
    r"\biptables\s+(-F|--flush)\b",
    r"\bnft\s+flush\b",
    r"\buserdel\b", r"\bgroupdel\b",
    r"\bpasswd\s+root\b",
    r"\bmount\s+-o\s+remount.*,\s*ro\b",
    r"\bsystemctl\s+(stop|disable|mask)\s+(ssh|sshd|network|NetworkManager|systemd-networkd)\b",
]

_HIGH_PATTERNS = [
    r"\bkill\b", r"\bpkill\b", r"\bkillall\b",
    r"\brm\b.*-[a-z]*r", r"\brm\b.*-[a-z]*f",
    r"\btruncate\b", r"\bshred\b",
    r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(ba)?sh\b",
    r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(z)?sh\b",
    r"\bsystemctl\s+(stop|disable|mask|kill)\b",
    r"\bservice\s+\S+\s+(stop|disable)\b",
    r"\bchmod\s+.*-R\b", r"\bchown\s+.*-R\b",
    r"\b(ufw|firewall-cmd)\s+(disable|remove)\b",
    r"\bcrontab\s+-r\b",
    r"\bgit\s+push\s+.*--force\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bgit\s+clean\s+.*-[a-z]*f",
    r"\bgit\s+checkout\s+--\s+\.",
    r"\bdocker\s+(rm|rmi|system\s+prune|volume\s+rm)\b",
    r"\bkubectl\s+delete\b",
]

_MEDIUM_PATTERNS = [
    r"\bsudo\b", r"\bdoas\b", r"\bsu\b",
    r"\b(apt|apt-get|dnf|yum|pacman|zypper|apk|brew)\s+(install|upgrade|update|remove|purge|autoremove|dist-upgrade)\b",
    r"\b(dpkg)\s+(-i|--install)\b",
    r"\b(pip|pip3|pipenv|poetry|uv)\s+(install|sync|add)\b",
    r"\b(npm|yarn|pnpm|bun)\s+(install|add|ci)\b",
    r"\b(cargo|go|gem|bundle|composer)\s+(install|add|update|build)\b",
    r"\b(curl|wget)\b",
    r"\b(ssh|scp|sftp|rsync)\b",
    r"\b(systemctl|service)\s+(start|restart|enable|reload|daemon-reload)\b",
    r"\b(mount|umount)\b",
    r"\b(useradd|groupadd|usermod|groupmod|passwd|visudo|update-alternatives)\b",
    r"\b(iptables|nft|ufw|firewall-cmd)\b",
    r"\b(git\s+(push|pull|fetch|clone|reset|rebase|merge|stash\s+(apply|pop|drop)))\b",
    r"\b(sed|perl|awk)\s+.*-i\b",
    r"\b(tee|cp|mv|install)\b.*(/etc/|/usr/|/var/|/bin/|/sbin/)",
    r"\bchmod\b", r"\bchown\b",
    r"\b(crontab|at)\b",
    r"\b(docker|podman)\s+(run|exec|pull|push|build|compose)\b",
    r"\b(kubectl)\b",
    r"\b(ufw|iptables)\b",
    r"\b(timedatectl|hostnamectl|localectl|loginctl|sysctl|modprobe|insmod|rmmod|swapon|swapoff)\b",
]

_LOW_PATTERNS = [
    r"\bchmod\s+(\+x|u\+x|a\+x|755|700|u+x)\b",
    r"\bmkdir\s+(-p\s+)?\b",
    r"\btouch\b",
    r"\bln\s+(-s\s+)?\b",
    r"\b(tee|cp|mv)\b",
    r"\bchmod\b",
]

_COMPILED_DESTRUCTIVE = [re.compile(p) for p in _DESTRUCTIVE_PATTERNS]
_COMPILED_HIGH = [re.compile(p) for p in _HIGH_PATTERNS]
_COMPILED_MEDIUM = [re.compile(p) for p in _MEDIUM_PATTERNS]
_COMPILED_LOW = [re.compile(p) for p in _LOW_PATTERNS]


def _matches_any(patterns, text: str) -> bool:
    return any(p.search(text) for p in patterns)


def assess_command(command: str) -> Risk:
    """Classify a full command line (all segments considered)."""
    if not command or not command.strip():
        return Risk.SAFE
    text = command
    if _matches_any(_COMPILED_DESTRUCTIVE, text):
        return Risk.DESTRUCTIVE
    if _matches_any(_COMPILED_HIGH, text):
        return Risk.HIGH
    # LOW patterns are more specific subsets of MEDIUM (e.g. chmod +x vs chmod);
    # check them first so chmod +x is LOW not MEDIUM.
    if _matches_any(_COMPILED_LOW, text):
        return Risk.LOW
    if _matches_any(_COMPILED_MEDIUM, text):
        return Risk.MEDIUM
    return Risk.SAFE


def assess_correction_text(original: str, corrected: str) -> Risk:
    """Risk of applying `corrected` instead of `original`.

    A correction that introduces new privilege, deletion, or termination
    beyond what the user typed is escalated even if the original was
    already risky.
    """
    base = assess_command(corrected)
    # Escalations introduced by the correction itself.
    if "sudo" in corrected and "sudo" not in original and base < Risk.MEDIUM:
        return Risk.MEDIUM
    if re.search(r"\bkill\b|\bpkill\b", corrected) and not re.search(
            r"\bkill\b|\bpkill\b", original):
        return max(base, Risk.HIGH)
    if re.search(r"\brm\b", corrected) and not re.search(r"\brm\b", original):
        return max(base, Risk.HIGH)
    return base


def describe_risk(risk: Risk) -> str:
    return {
        Risk.SAFE: "safe (syntax/path fix only)",
        Risk.LOW: "low risk (minor local change)",
        Risk.MEDIUM: "medium risk (installs, config, privilege, or network)",
        Risk.HIGH: "high risk (deletion, termination, or service change)",
        Risk.DESTRUCTIVE: "destructive (potential data loss)",
    }[risk]
