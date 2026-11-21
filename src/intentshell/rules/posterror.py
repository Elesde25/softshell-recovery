"""Post-error recovery rules (run after a command fails).

These inspect the failed command + live system state (ports, disk,
project files) and propose a recovery.  They never re-run the original
command.
"""
from __future__ import annotations

import re

from ..parser import LineEditor, shell_quote
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

# Commands that need root for their common subcommands.
_PRIVILEGED = {
    "apt": {"install", "remove", "purge", "update", "upgrade",
            "dist-upgrade", "autoremove", "clean", "autoclean", "build-dep",
            "source", "check"},
    "apt-get": {"install", "remove", "purge", "update", "upgrade",
                "dist-upgrade", "autoremove", "clean", "autoclean",
                "build-dep", "source", "check"},
    "dpkg": {"-i", "--install", "--configure", "--remove", "--purge"},
    "systemctl": {"start", "stop", "restart", "enable", "disable", "mask",
                  "unmask", "daemon-reload", "edit", "kill", "revert"},
    "service": None,  # any service action
    "mount": None, "umount": None, "fdisk": None, "parted": None,
    "sgdisk": None, "lsblk": set(), "blkid": set(),
    "ufw": None, "iptables": None, "nft": None, "firewall-cmd": None,
    "useradd": None, "groupadd": None, "usermod": None, "groupmod": None,
    "passwd": None, "visudo": None, "update-alternatives": None,
    "dpkg-reconfigure": None, "hostnamectl": None, "timedatectl": None,
    "localectl": None, "loginctl": None, "sysctl": None, "modprobe": None,
    "insmod": None, "rmmod": None, "swapon": None, "swapoff": None,
    "mkfs": None, "mkswap": None, "reboot": None, "shutdown": None,
    "poweroff": None, "halt": None, "init": None, "snap": {"install", "remove", "refresh"},
    "flatpak": {"install", "remove", "uninstall", "update"},
    "journalctl": set(),  # read-only; never needs sudo for correction
    "ethtool": None, "iw": None, "rfkill": None, "crontab": {"-e", "-l"},
}

_COMMON_PORTS = (3000, 5173, 8000, 8080, 8888, 4200, 5000, 5432, 6379,
                 27017, 3306, 5678, 9000, 9090, 11434, 1234)

_SERVER_HINTS = ("dev", "serve", "start", "run", "http.server", "uvicorn",
                 "flask", "django", "rails", "preview", "listen", "watch")


@register
class SudoMissing(Rule):
    id = "sudo-missing"
    category = "privilege"
    modes = ("post",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None or seg.sudo:
            return None
        cmd = seg.command
        if cmd not in _PRIVILEGED:
            return None
        subs = _PRIVILEGED[cmd]
        if subs is not None:
            args = seg.arg_values
            # find first non-flag arg as subcommand
            sub = next((a for a in args if not a.startswith("-")), None)
            if sub is not None and sub not in subs:
                return None
            if sub is None and cmd in ("apt", "apt-get", "dpkg", "systemctl",
                                       "snap", "flatpak"):
                return None
        # already root?
        import os
        if os.geteuid() == 0:
            return None
        editor = LineEditor(ac.parsed)
        editor.prepend("sudo ")
        return Correction(
            corrected=editor.build(),
            explanation=f"'{cmd}' usually requires root privileges.",
            confidence=0.82, risk=Risk.MEDIUM,
            category=self.category, rule_id=self.id)


@register
class PortConflict(Rule):
    id = "port-conflict"
    category = "process"
    modes = ("post",)

    def _ports_from_command(self, ac) -> list[int]:
        ports: list[int] = []
        text = ac.parsed.original
        for m in re.finditer(r"(?:--port|-p|PORT=|:|localhost:)(\d{2,5})\b", text):
            p = int(m.group(1))
            if 1 <= p <= 65535:
                ports.append(p)
        if not ports:
            low = text.lower()
            if any(h in low for h in _SERVER_HINTS):
                ports = list(_COMMON_PORTS)
        return ports

    def find(self, ac):
        ports = self._ports_from_command(ac)
        if not ports:
            return None
        for port in ports:
            owner = ac.ctx.port_owner(port)
            if owner:
                pid, proc = owner["pid"], owner["process"]
                editor = LineEditor(ac.parsed)
                # The "correction" is a kill command; the analyzer presents
                # it as an option (HIGH risk -> always confirmed).
                return Correction(
                    corrected=f"kill {pid}",
                    explanation=(f"Port {port} is occupied by {proc} "
                                 f"(PID {pid})."),
                    confidence=0.92, risk=Risk.HIGH,
                    category=self.category, rule_id=self.id,
                )
        return None


@register
class MissingDependency(Rule):
    id = "missing-dependency"
    category = "dependency"
    modes = ("post",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        cmd = seg.command
        args = seg.arg_values
        files = set(ac.ctx.cwd_files())
        editor = LineEditor(ac.parsed)
        if cmd in ("npm", "npx", "yarn", "pnpm") and "package.json" in files:
            if "node_modules" not in files:
                return Correction(
                    corrected=f"npm install && {editor.build()}",
                    explanation=("Project dependencies are not installed "
                                 "(no node_modules)."),
                    confidence=0.78, risk=Risk.MEDIUM,
                    category=self.category, rule_id=self.id)
        if cmd in ("bundle", "bundler") and "Gemfile" in files:
            if "vendor/bundle" not in files:
                return Correction(
                    corrected=f"bundle install && {editor.build()}",
                    explanation="Gems are not installed for this project.",
                    confidence=0.75, risk=Risk.MEDIUM,
                    category=self.category, rule_id=self.id)
        if cmd in ("pip", "pip3", "python3", "python") and "requirements.txt" in files:
            if args and args[0] == "install":
                return None
            # only suggest when a script is being run and deps likely missing
            if cmd in ("python3", "python") and args:
                return Correction(
                    corrected=(f"pip3 install -r requirements.txt && "
                               f"{editor.build()}"),
                    explanation=("This project has requirements.txt; "
                                 "dependencies may be missing."),
                    confidence=0.6, risk=Risk.MEDIUM,
                    category=self.category, rule_id=self.id)
        return None


@register
class DiskFull(Rule):
    id = "disk-full"
    category = "diagnostic"
    modes = ("post",)

    def find(self, ac):
        pct = ac.ctx.disk_usage_root()
        if pct is None or pct < 90:
            return None
        return Correction(
            corrected="df -h / && du -sh ~/* 2>/dev/null | sort -h | tail -20",
            explanation=(f"The filesystem is {pct:.0f}% full; "
                         "here is a disk usage overview."),
            confidence=0.7, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)
