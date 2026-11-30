"""ShellSpeak deterministic dictionary — command/flag → plain English.

Authoritative source for token explanations. Never invents unknown
semantics; unknown tokens are explicitly labeled. Extend via config
or user custom entries in learning DB.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TokenExplanation:
    """Explanation for a single token (command, flag, or argument)."""
    token: str
    meaning: str
    category: str = "flag"  # command | flag | arg | subcommand
    certainty: float = 1.0  # 1.0 = deterministic, <1.0 = AI/uncertain
    aliases: tuple[str, ...] = ()


# Core command dictionary: command -> { base, flags, subcommands, args }
SHELLSPEAK_DICT: dict[str, dict[str, Any]] = {
    "chmod": {
        "base": "change file permissions",
        "flags": {
            "u+x": "allow owner to execute",
            "u-x": "remove owner execute",
            "g+w": "allow group to write",
            "g-w": "remove group write",
            "o+r": "allow others to read",
            "o-r": "remove others read",
            "a+r": "allow all to read",
            "a+rw": "allow all to read & write",
            "a+rwx": "allow all full access",
            "u=rwx,g=rx,o=rx": "owner full, group/others read+execute",
            "-R": "recursive (apply to directories and contents)",
            "--reference": "copy permissions from reference file",
        },
        "args": {
            "mode": "permission mode (symbolic like u+x or octal like 755)",
            "file": "target file or directory",
        },
        "examples": [
            ("chmod u+x ./install.sh", "change permissions / allow owner to execute / this script"),
            ("chmod 755 script.sh", "change permissions / owner read+write+execute / group read+execute / others read+execute / script.sh"),
        ],
    },
    "chown": {
        "base": "change file owner and group",
        "flags": {
            "-R": "recursive",
            "--reference": "copy owner/group from reference file",
        },
        "args": {
            "owner": "new owner (user[:group])",
            "file": "target file or directory",
        },
    },
    "apt": {
        "base": "package manager (Debian/Ubuntu)",
        "subcommands": {
            "install": "install packages",
            "remove": "remove packages",
            "purge": "remove packages and config files",
            "update": "refresh package lists from repositories",
            "upgrade": "upgrade all installed packages",
            "full-upgrade": "upgrade with dependency resolution",
            "autoremove": "remove unused dependencies",
            "search": "search for packages",
            "show": "show package details",
            "list": "list packages",
            "policy": "show package version priorities",
        },
        "flags": {
            "-y": "assume yes to prompts",
            "--reinstall": "reinstall already installed packages",
            "--fix-broken": "attempt to fix broken dependencies",
            "--no-install-recommends": "skip recommended packages",
            "-s": "simulate (dry-run)",
            "--dry-run": "simulate without making changes",
        },
        "args": {
            "package": "package name(s)",
        },
    },
    "apt-get": {
        "base": "package manager (lower-level)",
        "subcommands": {
            "install": "install packages",
            "remove": "remove packages",
            "update": "refresh package lists",
            "upgrade": "upgrade packages",
            "dist-upgrade": "smart upgrade with dependency changes",
        },
        "flags": {
            "-y": "assume yes",
            "--reinstall": "reinstall packages",
            "-f": "fix broken",
        },
    },
    "dpkg": {
        "base": "Debian package manager (low-level)",
        "subcommands": {
            "-i": "install .deb file",
            "--install": "install .deb file",
            "-r": "remove package",
            "--remove": "remove package",
            "-P": "purge package",
            "--purge": "purge package",
            "-l": "list installed packages",
            "-L": "list files in package",
            "-c": "list contents of .deb",
            "--configure": "configure unpacked package",
        },
        "flags": {
            "--force-overwrite": "overwrite existing files",
            "--dry-run": "simulate without changes",
        },
    },
    "git": {
        "base": "version control",
        "subcommands": {
            "init": "initialize new repository",
            "clone": "clone remote repository",
            "add": "stage files for commit",
            "commit": "create commit",
            "status": "show working tree status",
            "log": "show commit history",
            "diff": "show changes",
            "branch": "list/create/delete branches",
            "checkout": "switch branches or restore files",
            "switch": "switch branches (newer)",
            "merge": "merge branches",
            "rebase": "reapply commits on another base",
            "pull": "fetch and merge from remote",
            "push": "push to remote",
            "fetch": "download from remote",
            "remote": "manage remotes",
            "stash": "stash changes",
            "reset": "reset HEAD",
            "restore": "restore files (newer)",
            "show": "show object details",
            "tag": "manage tags",
            "config": "get/set config",
        },
        "flags": {
            "-a": "all (branches, tags, etc.)",
            "-m": "commit message",
            "--amend": "amend last commit",
            "--oneline": "compact log format",
            "--graph": "graphical log",
            "--stat": "show diffstat",
            "-p": "show patches",
            "--hard": "reset hard (discard changes)",
            "--soft": "reset soft (keep changes staged)",
            "--mixed": "reset mixed (default, keep changes unstaged)",
            "-u": "set upstream",
            "-f": "force",
            "--force-with-lease": "safer force push",
            "--rebase": "rebase instead of merge on pull",
        },
        "args": {
            "branch": "branch name",
            "remote": "remote name (usually origin)",
            "commit": "commit hash or reference",
            "file": "file path",
        },
    },
    "docker": {
        "base": "container platform",
        "subcommands": {
            "run": "run a container",
            "build": "build image from Dockerfile",
            "pull": "pull image from registry",
            "push": "push image to registry",
            "ps": "list containers",
            "images": "list images",
            "exec": "run command in running container",
            "logs": "show container logs",
            "stop": "stop container",
            "start": "start container",
            "restart": "restart container",
            "rm": "remove container",
            "rmi": "remove image",
            "system": "system commands (prune, df, etc.)",
            "compose": "docker compose (v2)",
            "network": "manage networks",
            "volume": "manage volumes",
        },
        "flags": {
            "-d": "detached (background)",
            "-it": "interactive TTY",
            "--rm": "auto-remove on exit",
            "-p": "publish port (host:container)",
            "-v": "mount volume (host:container)",
            "--name": "container name",
            "-e": "environment variable",
            "--network": "network to connect",
            "--restart": "restart policy",
            "-f": "Dockerfile path (build)",
            "-t": "tag name (build)",
            "--no-cache": "don't use build cache",
        },
    },
    "systemctl": {
        "base": "systemd service manager",
        "subcommands": {
            "start": "start service",
            "stop": "stop service",
            "restart": "restart service",
            "reload": "reload config",
            "enable": "enable at boot",
            "disable": "disable at boot",
            "status": "show status",
            "is-active": "check if active",
            "is-enabled": "check if enabled",
            "list-units": "list units",
            "list-unit-files": "list unit files",
            "daemon-reload": "reload systemd config",
            "cat": "show unit file",
            "edit": "edit unit file",
            "mask": "mask unit",
            "unmask": "unmask unit",
        },
        "flags": {
            "--user": "user service (not system)",
            "--now": "start/stop immediately with enable/disable",
            "--no-block": "don't wait for completion",
            "-l": "full output (no pager)",
        },
    },
    "journalctl": {
        "base": "systemd journal viewer",
        "flags": {
            "-u": "filter by unit",
            "-f": "follow (tail -f)",
            "-n": "last N lines",
            "--since": "show since time",
            "--until": "show until time",
            "-p": "filter by priority",
            "-k": "kernel messages only",
            "-b": "this boot",
            "-b-1": "previous boot",
            "--vacuum-size": "limit journal size",
            "--vacuum-time": "limit journal age",
            "--no-pager": "disable pager",
            "-o": "output format (json, short, etc.)",
            "--grep": "filter by pattern",
        },
    },
    "ss": {
        "base": "socket statistics (modern netstat)",
        "flags": {
            "-t": "TCP",
            "-u": "UDP",
            "-l": "listening",
            "-p": "show process",
            "-n": "numeric (no resolve)",
            "-a": "all (listening + non-listening)",
            "-4": "IPv4 only",
            "-6": "IPv6 only",
            "-e": "extended info",
            "-i": "internal TCP info",
            "-m": "socket memory",
        },
    },
    "lsof": {
        "base": "list open files",
        "flags": {
            "-i": "Internet files (add :port for specific)",
            "-p": "filter by PID",
            "-u": "filter by user",
            "-c": "filter by command name",
            "+D": "directory recursively",
            "-n": "no hostname resolution",
            "-P": "no port name resolution",
        },
    },
    "tar": {
        "base": "archive utility",
        "flags": {
            "-c": "create archive",
            "-x": "extract archive",
            "-t": "list archive contents",
            "-v": "verbose",
            "-f": "archive file",
            "-z": "gzip compression",
            "-j": "bzip2 compression",
            "-J": "xz compression",
            "--zstd": "zstd compression",
            "-C": "change to directory",
            "--strip-components": "strip leading path components",
            "--exclude": "exclude pattern",
            "--wildcards": "use wildcards in patterns",
        },
    },
    "unzip": {
        "base": "extract ZIP archives",
        "flags": {
            "-l": "list contents",
            "-d": "extract to directory",
            "-o": "overwrite without prompt",
            "-q": "quiet",
            "-t": "test archive integrity",
        },
    },
    "zip": {
        "base": "create ZIP archives",
        "flags": {
            "-r": "recursive",
            "-q": "quiet",
            "-9": "max compression",
            "-e": "encrypt",
            "-x": "exclude pattern",
        },
    },
    "rsync": {
        "base": "sync files and directories",
        "flags": {
            "-a": "archive mode (preserves perms, times, symlinks)",
            "-v": "verbose",
            "-z": "compress",
            "-h": "human-readable",
            "-P": "progress + partial",
            "--progress": "show progress",
            "--delete": "delete extraneous files on destination",
            "--exclude": "exclude pattern",
            "--dry-run": "simulate without changes",
            "-e": "specify remote shell (ssh)",
        },
    },
    "cp": {
        "base": "copy files",
        "flags": {
            "-r": "recursive (directories)",
            "-R": "recursive",
            "-a": "archive (preserve all)",
            "-p": "preserve attributes",
            "-f": "force",
            "-i": "interactive",
            "-n": "no clobber",
            "-u": "update (copy only newer)",
            "-v": "verbose",
            "-L": "follow symlinks",
            "-P": "don't follow symlinks",
        },
    },
    "mv": {
        "base": "move/rename files",
        "flags": {
            "-f": "force",
            "-i": "interactive",
            "-n": "no clobber",
            "-u": "update (move only newer)",
            "-v": "verbose",
            "-T": "treat destination as normal file",
        },
    },
    "rm": {
        "base": "remove files",
        "flags": {
            "-r": "recursive (directories)",
            "-R": "recursive",
            "-f": "force (ignore nonexistent, no prompt)",
            "-i": "interactive",
            "-I": "prompt once for >3 files",
            "-v": "verbose",
            "-d": "remove empty directories",
            "--preserve-root": "don't remove / (default)",
            "--no-preserve-root": "DANGEROUS: allow removing /",
        },
    },
    "mkdir": {
        "base": "create directories",
        "flags": {
            "-p": "create parent directories as needed",
            "-v": "verbose",
            "-m": "set mode (e.g., 755)",
        },
    },
    "find": {
        "base": "find files",
        "flags": {
            "-name": "match name (glob)",
            "-iname": "case-insensitive name",
            "-type": "file type (f=file, d=dir, l=symlink)",
            "-size": "match size (+/-N c/k/M/G)",
            "-mtime": "modified N days ago",
            "-ctime": "changed N days ago",
            "-atime": "accessed N days ago",
            "-exec": "run command on each match",
            "-delete": "delete matches",
            "-maxdepth": "max directory depth",
            "-mindepth": "min directory depth",
            "-path": "match full path",
            "-prune": "don't descend",
        },
    },
    "grep": {
        "base": "search text patterns",
        "flags": {
            "-r": "recursive",
            "-R": "recursive (follow symlinks)",
            "-i": "case-insensitive",
            "-v": "invert match",
            "-n": "show line numbers",
            "-l": "files with matches only",
            "-L": "files without matches",
            "-c": "count matches",
            "-o": "only matching part",
            "-E": "extended regex",
            "-P": "Perl regex",
            "-F": "fixed strings (no regex)",
            "-w": "whole word",
            "-x": "whole line",
            "-A": "context after",
            "-B": "context before",
            "-C": "context both",
            "--color": "colorize output",
            "--exclude": "exclude pattern",
            "--include": "include pattern",
        },
    },
    "sed": {
        "base": "stream editor",
        "flags": {
            "-e": "script expression",
            "-f": "script file",
            "-n": "suppress automatic printing",
            "-i": "edit in-place",
            "-r": "extended regex",
            "-E": "extended regex (BSD/GNU)",
        },
        "patterns": {
            "s/old/new/": "substitute",
            "s/old/new/g": "substitute globally",
            "d": "delete line",
            "p": "print line",
        },
    },
    "awk": {
        "base": "text processing",
        "flags": {
            "-F": "field separator",
            "-v": "set variable",
            "-f": "program file",
        },
    },
    "curl": {
        "base": "transfer data with URLs",
        "flags": {
            "-X": "HTTP method",
            "-H": "header",
            "-d": "POST data",
            "-G": "GET with data",
            "-u": "user:password",
            "-b": "cookie file/string",
            "-c": "cookie jar",
            "-L": "follow redirects",
            "-s": "silent",
            "-S": "show errors with -s",
            "-o": "output file",
            "-O": "remote filename",
            "-w": "write-out format",
            "-v": "verbose",
            "-I": "HEAD only",
            "-k": "insecure (no cert verify)",
            "--max-time": "timeout seconds",
            "--connect-timeout": "connect timeout",
        },
    },
    "wget": {
        "base": "download files",
        "flags": {
            "-O": "output file",
            "-c": "continue partial",
            "-r": "recursive",
            "-l": "max depth",
            "-np": "no parent",
            "-q": "quiet",
            "-v": "verbose",
            "--timeout": "timeout seconds",
            "--tries": "retry count",
            "--no-check-certificate": "skip SSL verify",
        },
    },
    "ssh": {
        "base": "secure shell remote login",
        "flags": {
            "-p": "port",
            "-i": "identity file (private key)",
            "-l": "login user",
            "-L": "local port forward",
            "-R": "remote port forward",
            "-D": "dynamic port forward (SOCKS)",
            "-N": "no remote command",
            "-f": "background after auth",
            "-T": "disable pseudo-terminal",
            "-o": "ssh option",
            "-v": "verbose",
            "-A": "forward agent",
            "-X": "forward X11",
        },
    },
    "scp": {
        "base": "secure copy over SSH",
        "flags": {
            "-r": "recursive",
            "-p": "preserve times/modes",
            "-P": "port",
            "-i": "identity file",
            "-C": "compress",
            "-l": "limit bandwidth (Kbit/s)",
            "-o": "ssh option",
        },
    },
    "sudo": {
        "base": "execute as another user (default root)",
        "flags": {
            "-u": "run as specific user",
            "-g": "run as specific group",
            "-l": "list allowed commands",
            "-v": "validate timestamp",
            "-k": "invalidate timestamp",
            "-n": "non-interactive (fail if prompt needed)",
            "-s": "run shell",
            "-i": "simulate initial login",
            "-E": "preserve environment",
            "--preserve-env": "preserve specific env vars",
        },
    },
    "make": {
        "base": "build automation",
        "flags": {
            "-j": "parallel jobs",
            "-k": "continue on error",
            "-n": "dry-run (print commands)",
            "-s": "silent",
            "-C": "change directory",
            "-f": "makefile name",
            "-B": "force rebuild",
            "clean": "remove build artifacts",
            "install": "install build output",
            "test": "run tests",
        },
    },
    "npm": {
        "base": "Node.js package manager",
        "subcommands": {
            "install": "install dependencies",
            "ci": "clean install (from package-lock.json)",
            "update": "update packages",
            "uninstall": "remove package",
            "run": "run script from package.json",
            "start": "run start script",
            "test": "run test script",
            "build": "run build script",
            "publish": "publish package",
            "pack": "create tarball",
            "audit": "security audit",
            "outdated": "check outdated packages",
            "list": "list installed",
            "cache": "cache commands",
        },
        "flags": {
            "--save": "save to dependencies (default)",
            "--save-dev": "save to devDependencies",
            "--save-peer": "save to peerDependencies",
            "--save-optional": "save to optionalDependencies",
            "--no-save": "don't save to package.json",
            "--legacy-peer-deps": "ignore peer dep conflicts",
            "--force": "force",
            "-g": "global",
            "--prefix": "project directory",
        },
    },
    "yarn": {
        "base": "alternative Node.js package manager",
        "subcommands": {
            "add": "add package",
            "remove": "remove package",
            "upgrade": "upgrade packages",
            "install": "install dependencies",
            "run": "run script",
            "build": "run build script",
            "test": "run test",
        },
    },
    "pip": {
        "base": "Python package installer",
        "subcommands": {
            "install": "install packages",
            "uninstall": "uninstall packages",
            "list": "list installed",
            "show": "show package info",
            "search": "search PyPI",
            "freeze": "output installed in requirements format",
            "check": "verify dependencies",
            "cache": "cache commands",
            "config": "manage config",
        },
        "flags": {
            "-r": "requirements file",
            "-e": "editable install",
            "--upgrade": "upgrade to latest",
            "--no-deps": "don't install dependencies",
            "--force-reinstall": "reinstall even if up-to-date",
            "--no-cache-dir": "disable cache",
            "--index-url": "alternative index",
            "--extra-index-url": "additional index",
            "--user": "user install",
            "--target": "install to directory",
        },
    },
    "python3": {
        "base": "Python 3 interpreter",
        "flags": {
            "-m": "run module as script",
            "-c": "execute string",
            "-i": "interactive after script",
            "-O": "optimize (remove asserts)",
            "-u": "unbuffered stdout/stderr",
            "-v": "verbose import tracing",
            "-B": "don't write .pyc files",
            "-X": "implementation-specific options",
        },
    },
    "python": {
        "base": "Python interpreter (may be 2 or 3)",
        "flags": {
            "-m": "run module as script",
            "-c": "execute string",
            "-i": "interactive",
        },
    },
    "bash": {
        "base": "Bourne-Again SHell",
        "flags": {
            "-c": "command string",
            "-i": "interactive",
            "-l": "login shell",
            "-n": "syntax check only",
            "-x": "trace execution (xtrace)",
            "-v": "verbose",
            "-e": "exit on error",
            "-u": "treat unset as error",
            "-o": "set shell option",
        },
    },
    "zsh": {
        "base": "Z Shell",
        "flags": {
            "-c": "command string",
            "-i": "interactive",
            "-l": "login shell",
            "-f": "no rc files",
            "-x": "trace",
            "-v": "verbose",
        },
    },
    "cat": {
        "base": "concatenate and print files",
        "flags": {
            "-n": "number lines",
            "-A": "show all (tabs, ends, etc.)",
            "-e": "show end-of-line as $",
            "-t": "show tabs as ^I",
            "-s": "squeeze blank lines",
        },
    },
    "less": {
        "base": "pager (view file)",
        "flags": {
            "-N": "line numbers",
            "-S": "chop long lines",
            "-R": "raw ANSI colors",
            "-i": "case-insensitive search",
            "-M": "verbose prompt",
            "+F": "follow (tail -f mode)",
        },
    },
    "head": {
        "base": "first lines of file",
        "flags": {
            "-n": "number of lines",
            "-c": "number of bytes",
        },
    },
    "tail": {
        "base": "last lines of file",
        "flags": {
            "-n": "number of lines",
            "-c": "number of bytes",
            "-f": "follow (live)",
            "-F": "follow with retry (log rotation)",
        },
    },
    "ls": {
        "base": "list directory contents",
        "flags": {
            "-l": "long format",
            "-a": "all (including hidden)",
            "-A": "almost all (no . ..)",
            "-h": "human-readable sizes",
            "-t": "sort by time",
            "-r": "reverse sort",
            "-S": "sort by size",
            "-F": "append type indicator",
            "--color": "colorize",
            "-1": "one per line",
            "-d": "list directory itself",
        },
    },
    "cd": {
        "base": "change directory",
        "args": {
            "dir": "target directory (default: $HOME)",
        },
    },
    "pwd": {
        "base": "print working directory",
        "flags": {
            "-L": "logical (follow symlinks, default)",
            "-P": "physical (resolve symlinks)",
        },
    },
    "df": {
        "base": "disk free space",
        "flags": {
            "-h": "human-readable",
            "-H": "human-readable (SI units)",
            "-T": "show filesystem type",
            "-i": "inodes instead of blocks",
            "-x": "exclude filesystem type",
            "-l": "local only",
        },
    },
    "du": {
        "base": "disk usage",
        "flags": {
            "-h": "human-readable",
            "-s": "summarize (total only)",
            "-d": "max depth",
            "-a": "all files (not just dirs)",
            "-c": "grand total",
            "--exclude": "exclude pattern",
        },
    },
    "free": {
        "base": "memory usage",
        "flags": {
            "-h": "human-readable",
            "-g": "gigabytes",
            "-m": "megabytes",
            "-k": "kilobytes",
            "-b": "bytes",
            "-s": "update interval (seconds)",
            "-w": "wide output",
        },
    },
    "top": {
        "base": "process viewer",
        "flags": {
            "-b": "batch mode",
            "-n": "iterations",
            "-d": "delay seconds",
            "-u": "filter by user",
            "-p": "filter by PID",
        },
    },
    "htop": {
        "base": "interactive process viewer",
        "flags": {
            "-d": "delay",
            "-u": "user",
            "-p": "PID",
            "-s": "sort column",
        },
    },
    "ps": {
        "base": "process snapshot",
        "flags": {
            "aux": "all users, full format",
            "-ef": "full format",
            "-o": "custom format",
            "--sort": "sort order",
            "--forest": "tree view",
        },
    },
    "kill": {
        "base": "send signal to process",
        "flags": {
            "-l": "list signals",
            "-s": "signal name/number",
            "-9": "SIGKILL (force)",
            "-15": "SIGTERM (graceful, default)",
            "-1": "SIGHUP",
            "-2": "SIGINT",
            "-3": "SIGQUIT",
        },
        "args": {
            "pid": "process ID",
        },
    },
    "killall": {
        "base": "kill by name",
        "flags": {
            "-i": "interactive",
            "-r": "regex match",
            "-u": "user",
            "-w": "wait for death",
        },
    },
    "pkill": {
        "base": "signal by name/pattern",
        "flags": {
            "-f": "match full command line",
            "-x": "exact match",
            "-u": "user",
            "-P": "parent PID",
            "-n": "newest",
            "-o": "oldest",
        },
    },
    "nvidia-smi": {
        "base": "NVIDIA GPU monitor",
        "flags": {
            "-l": "loop (interval ms)",
            "-q": "query all",
            "-i": "GPU index",
            "--format": "output format (csv, json, xml)",
            "--query-gpu": "query specific GPU fields",
            "--query-compute-apps": "query compute apps",
        },
    },
    "lsblk": {
        "base": "list block devices",
        "flags": {
            "-f": "filesystem info",
            "-o": "custom columns",
            "-J": "JSON output",
            "-T": "topology",
            "-p": "full paths",
            "-e": "exclude major numbers",
        },
    },
    "mount": {
        "base": "mount filesystem",
        "flags": {
            "-a": "mount all from fstab",
            "-t": "filesystem type",
            "-o": "mount options",
            "-r": "read-only",
            "-w": "read-write",
            "-L": "by label",
            "-U": "by UUID",
            "--bind": "bind mount",
            "--move": "move mount",
        },
    },
    "umount": {
        "base": "unmount filesystem",
        "flags": {
            "-a": "unmount all",
            "-f": "force",
            "-l": "lazy (detach now, cleanup later)",
            "-R": "recursive (unmount children)",
        },
    },
    "systemd-analyze": {
        "base": "systemd boot/performance analysis",
        "subcommands": {
            "time": "boot time breakdown",
            "blame": "unit startup times",
            "critical-chain": "critical path",
            "plot": "SVG plot",
        },
    },
    "timedatectl": {
        "base": "time/date control",
        "subcommands": {
            "status": "show status",
            "set-time": "set time",
            "set-timezone": "set timezone",
            "list-timezones": "list zones",
            "set-ntp": "enable/disable NTP",
        },
    },
    "hostnamectl": {
        "base": "hostname control",
        "subcommands": {
            "status": "show status",
            "set-hostname": "set hostname",
            "set-icon-name": "set icon",
            "set-chassis": "set chassis type",
        },
    },
    "localectl": {
        "base": "locale/keyboard control",
        "subcommands": {
            "status": "show status",
            "set-locale": "set locale",
            "set-keymap": "set keymap",
            "list-locales": "list locales",
            "list-keymaps": "list keymaps",
        },
    },
    "nmcli": {
        "base": "NetworkManager CLI",
        "subcommands": {
            "device": "manage devices",
            "connection": "manage connections",
            "radio": "radio switches",
            "networking": "networking on/off",
            "general": "general status",
            "agent": "secret agent",
            "monitor": "monitor changes",
        },
    },
    "ip": {
        "base": "IP routing/addressing",
        "subcommands": {
            "addr": "addresses",
            "link": "link devices",
            "route": "routing table",
            "neigh": "neighbor table",
            "rule": "routing policy",
            "tunnel": "tunnels",
        },
        "flags": {
            "-4": "IPv4",
            "-6": "IPv6",
            "-j": "JSON output",
            "-p": "pretty",
            "-s": "statistics",
            "-b": "brief",
        },
    },
    "ping": {
        "base": "ICMP echo test",
        "flags": {
            "-c": "count",
            "-i": "interval",
            "-W": "timeout",
            "-s": "packet size",
            "-4": "IPv4",
            "-6": "IPv6",
            "-D": "timestamps",
        },
    },
    "traceroute": {
        "base": "trace route to host",
        "flags": {
            "-n": "no resolve",
            "-m": "max hops",
            "-f": "first TTL",
            "-w": "wait time",
            "-q": "probes per hop",
            "-I": "ICMP",
            "-T": "TCP SYN",
            "-U": "UDP",
        },
    },
    "dig": {
        "base": "DNS lookup",
        "flags": {
            "+short": "short answer",
            "+trace": "trace delegation",
            "+noall": "clear all display flags",
            "+answer": "show answer section",
            "+authority": "show authority",
            "+additional": "show additional",
            "+stats": "show stats",
            "@server": "query specific server",
            "-t": "record type (A, AAAA, MX, TXT, etc.)",
            "-x": "reverse lookup",
        },
    },
    "nslookup": {
        "base": "DNS query (interactive)",
        "flags": {
            "-type": "record type",
            "-query": "query type",
            "-timeout": "timeout",
            "-retry": "retries",
        },
    },
    "whois": {
        "base": "WHOIS domain lookup",
        "flags": {
            "-h": "server",
            "-p": "port",
        },
    },
    "openssl": {
        "base": "OpenSSL toolkit",
        "subcommands": {
            "x509": "certificate ops",
            "req": "CSR ops",
            "rsa": "RSA key ops",
            "ec": "EC key ops",
            "dgst": "digest/hash",
            "enc": "encrypt/decrypt",
            "rand": "random bytes",
            "version": "version info",
            "ciphers": "list ciphers",
            "s_client": "TLS client test",
            "s_server": "TLS server test",
        },
    },
    "ssh-keygen": {
        "base": "SSH key generator",
        "flags": {
            "-t": "type (rsa, ed25519, ecdsa)",
            "-b": "bits",
            "-f": "filename",
            "-C": "comment",
            "-N": "passphrase (empty for none)",
            "-p": "change passphrase",
            "-l": "show fingerprint",
            "-B": "show bubblebabble",
        },
    },
    "gpg": {
        "base": "GPG encryption/signing",
        "flags": {
            "--encrypt": "encrypt",
            "--decrypt": "decrypt",
            "--sign": "sign",
            "--verify": "verify signature",
            "--clearsign": "cleartext sign",
            "--detach-sign": "detached signature",
            "--armor": "ASCII armor",
            "-r": "recipient",
            "-u": "local user (signing key)",
            "--import": "import key",
            "--export": "export public key",
            "--export-secret-keys": "export private key",
            "--list-keys": "list public keys",
            "--list-secret-keys": "list private keys",
            "--gen-key": "generate key",
            "--full-generate-key": "full key gen",
            "--delete-key": "delete public key",
            "--delete-secret-key": "delete private key",
        },
    },
    "age": {
        "base": "modern file encryption",
        "flags": {
            "-e": "encrypt",
            "-d": "decrypt",
            "-r": "recipient",
            "-R": "recipient file",
            "-i": "identity (private key)",
            "-o": "output",
            "-p": "passphrase",
            "--passphrase": "passphrase from stdin",
        },
    },
    "sops": {
        "base": "secrets editor (age/GPG/KMS)",
        "flags": {
            "-e": "encrypt",
            "-d": "decrypt",
            "--age": "age recipient",
            "--pgp": "PGP fingerprint",
            "--kms": "AWS KMS ARN",
            "--in-place": "edit in place",
            "--input-type": "format (yaml, json, dotenv, etc.)",
            "--output-type": "output format",
        },
    },
}

# Path pattern explanations (for local paths like ./file, ~/dir, /abs/path)
PATH_PATTERNS = {
    r"^\./": "local file in current directory",
    r"^~/": "file in home directory",
    r"^~[^/]+/": "file in another user's home directory",
    r"^/": "absolute path from root",
    r"\.\./": "parent directory reference",
    r"\*": "wildcard (glob pattern)",
    r"\?": "single-char wildcard",
    r"\[.*\]": "character class glob",
    r"\{.*\}": "brace expansion",
}


def _normalize_token(token: str) -> str:
    """Normalize token for dictionary lookup."""
    return token.strip().lower()


def _match_path_pattern(token: str) -> str | None:
    """Match token against known path patterns."""
    import re
    for pattern, meaning in PATH_PATTERNS.items():
        if re.search(pattern, token):
            return meaning
    return None


def _is_flag(token: str) -> bool:
    """Check if token looks like a flag."""
    return token.startswith("-")


def _is_subcommand(tokens: list[str], cmd: str, index: int) -> bool:
    """Check if token at index is a subcommand of the main command."""
    if index == 0:
        return False
    cmd_entry = SHELLSPEAK_DICT.get(cmd.lower(), {})
    subcmds = cmd_entry.get("subcommands", {})
    return tokens[index] in subcmds


def explain_tokens(command_line: str) -> list[TokenExplanation]:
    """Parse command line and return explanations for each token.

    Returns list of TokenExplanation in command order.
    """
    import shlex
    try:
        tokens = shlex.split(command_line, posix=True)
    except ValueError:
        # Fallback for malformed lines
        tokens = command_line.split()

    if not tokens:
        return []

    cmd = tokens[0].lower()
    cmd_entry = SHELLSPEAK_DICT.get(cmd, {})
    results: list[TokenExplanation] = []
    
    # Track indices of tokens that are consumed as flag values (should be skipped)
    consumed_indices = set()

    for i, token in enumerate(tokens):
        # Skip tokens that were consumed as flag values
        if i in consumed_indices:
            continue
        norm = _normalize_token(token)

        # Main command
        if i == 0:
            base = cmd_entry.get("base", f"run {cmd}")
            results.append(TokenExplanation(
                token=token,
                meaning=base,
                category="command",
                certainty=1.0 if cmd in SHELLSPEAK_DICT else 0.5,
            ))
            continue

        # Check for subcommand
        if i == 1 and _is_subcommand(tokens, cmd, 1):
            sub = token
            sub_meaning = cmd_entry.get("subcommands", {}).get(sub, "subcommand")
            results.append(TokenExplanation(
                token=token,
                meaning=sub_meaning,
                category="subcommand",
                certainty=1.0,
            ))
            continue

        # Check for flag
        if _is_flag(token):
            flag_meaning = None
            certainty = 1.0

            # Check command-specific flags
            flags = cmd_entry.get("flags", {})
            flag_meaning = None
            if token in flags:
                flag_meaning = flags[token]
                # Check if this known flag takes a value
                if token in ("-o", "--output", "-f", "--file", "-c", "--config", "-m", "--message", "-i", "-I", "-b", "-B", "-D", "-L", "-R") and i + 1 < len(tokens):
                    if not _is_flag(tokens[i + 1]):
                        flag_meaning += f" (value: {tokens[i + 1]})"
                        consumed_indices.add(i + 1)
            else:
                # Check for combined short flags (e.g., -am -> -a -m)
                # Split and check each character for known single-char flags
                if token.startswith("-") and not token.startswith("--") and len(token) > 2:
                    combined_meanings = []
                    value_taking_chars = set()
                    for ch in token[1:]:
                        single_flag = "-" + ch
                        if single_flag in flags:
                            combined_meanings.append(flags[single_flag])
                            # Check if this flag takes a value
                            if single_flag in ("-m", "-o", "-f", "-c", "-i", "-I", "-b", "-B", "-D", "-L", "-R"):
                                value_taking_chars.add(ch)
                    if combined_meanings:
                        flag_meaning = ", ".join(combined_meanings)
                        certainty = 0.9
                        # If any sub-flag takes a value, mark the next token as its value
                        if value_taking_chars and i + 1 < len(tokens) and not _is_flag(tokens[i + 1]):
                            # The next token is a value for the last value-taking flag
                            last_value_flag = [c for c in reversed(token[1:]) if c in value_taking_chars]
                            if last_value_flag:
                                val_flag = "-" + last_value_flag[0]
                                flag_meaning += f" (value: {tokens[i + 1]})"
                                consumed_indices.add(i + 1)

                # Check for flag with value (e.g., -o value, --output=value)
                if flag_meaning is None:
                    for flag_key, flag_val in flags.items():
                        if flag_key.endswith("=") and token.startswith(flag_key):
                            flag_meaning = flag_val
                            break
                        if flag_key in ("-o", "--output", "-f", "--file", "-c", "--config", "-m", "--message") and i + 1 < len(tokens):
                            # These flags take a value argument
                            if not _is_flag(tokens[i + 1]):
                                flag_meaning = f"{flag_val} (value: {tokens[i + 1]})"
                                consumed_indices.add(i + 1)
                                break

                # Check common generic flags if still None
                if flag_meaning is None:
                    generic_flags = {
                        "-h": "help",
                        "--help": "help",
                        "-v": "verbose",
                        "--verbose": "verbose",
                        "-q": "quiet",
                        "--quiet": "quiet",
                        "-y": "assume yes",
                        "--yes": "assume yes",
                        "-f": "force",
                        "--force": "force",
                        "-i": "interactive",
                        "--interactive": "interactive",
                        "-n": "dry-run / no clobber",
                        "--dry-run": "simulate without changes",
                        "--version": "show version",
                        "-V": "show version",
                    }
                    flag_meaning = generic_flags.get(token)
                    if flag_meaning:
                        certainty = 0.8  # generic, not command-specific
                    else:
                        flag_meaning = "unknown flag"
                        certainty = 0.0

            results.append(TokenExplanation(
                token=token,
                meaning=flag_meaning,
                category="flag",
                certainty=certainty,
            ))
            continue

        # Check for argument (non-flag)
        arg_meaning = None
        certainty = 1.0

        # Check path patterns first
        path_meaning = _match_path_pattern(token)
        if path_meaning:
            arg_meaning = path_meaning
        else:
            # Check command-specific args
            args = cmd_entry.get("args", {})
            # Special handling for chmod: first non-flag arg is mode, rest are files
            if cmd == "chmod" and "mode" in args and "file" in args:
                # Count non-flag args seen so far
                non_flag_count = sum(1 for j in range(1, i+1) if not _is_flag(tokens[j]))
                if non_flag_count == 1:
                    arg_meaning = args["mode"]
                else:
                    arg_meaning = args["file"]
            # Heuristic: if we're at a position that expects an arg
            elif "file" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["file"]
            elif "package" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["package"]
            elif "dir" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["dir"]
            elif "mode" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["mode"]
            elif "owner" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["owner"]
            elif "remote" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["remote"]
            elif "branch" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["branch"]
            elif "commit" in args and i >= 1 and not _is_flag(token):
                arg_meaning = args["commit"]
            else:
                arg_meaning = "argument"

        results.append(TokenExplanation(
            token=token,
            meaning=arg_meaning,
            category="arg",
            certainty=certainty,
        ))

    return results


def format_explanation(explanations: list[TokenExplanation],
                       color: bool = True,
                       show_uncertainty: bool = True,
                       verbosity: str = "normal") -> str:
    """Format token explanations as aligned output.

    Args:
        explanations: List of TokenExplanation from explain_tokens
        color: Whether to use ANSI colors
        show_uncertainty: Whether to mark uncertain explanations
        verbosity: "quiet" | "normal" | "verbose"

    Returns:
        Formatted string with token → explanation alignment
    """
    if not explanations:
        return ""

    # Color codes
    if color:
        RESET = "\033[0m"
        BOLD = "\033[1m"
        DIM = "\033[2m"
        CYAN = "\033[36m"
        GREEN = "\033[32m"
        YELLOW = "\033[33m"
        RED = "\033[31m"
        MAGENTA = "\033[35m"
        BLUE = "\033[34m"
    else:
        RESET = BOLD = DIM = CYAN = GREEN = YELLOW = RED = MAGENTA = BLUE = ""

    # Category colors
    cat_colors = {
        "command": CYAN,
        "subcommand": BLUE,
        "flag": GREEN,
        "arg": YELLOW,
    }

    lines = []
    for exp in explanations:
        cat_color = cat_colors.get(exp.category, "")
        certainty_marker = ""
        if show_uncertainty and exp.certainty < 1.0:
            certainty_marker = f" {DIM}(~{int(exp.certainty*100)}% certain){RESET}"

        token_part = f"{BOLD}{cat_color}{exp.token}{RESET}"
        meaning_part = f"{exp.meaning}{certainty_marker}"

        if verbosity == "quiet":
            lines.append(f"{token_part}: {meaning_part}")
        else:
            lines.append(f"{token_part}  →  {meaning_part}")

    return "\n".join(lines)


def get_command_summary(command_line: str) -> str:
    """Get a one-line summary of what a command does."""
    explanations = explain_tokens(command_line)
    if not explanations:
        return "No command"
    cmd_exp = next((e for e in explanations if e.category == "command"), None)
    if cmd_exp:
        return cmd_exp.meaning
    return explanations[0].meaning