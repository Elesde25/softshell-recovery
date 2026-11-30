"""Shell School — Personalized terminal education.

Curriculum tracks, lessons, quizzes, practice mode, progress tracking,
achievements, and graduation. Integrates with ShellSpeak for explanations.
"""
from __future__ import annotations

# Minimal scaffold — full implementation in M7
SCHOOL_TRACKS = {
    "terminal": {"title": "Terminal Fundamentals", "lessons": 5, "description": "nav, edit, history, shortcuts"},
    "filesystem": {"title": "Filesystem Navigation", "lessons": 4, "description": "paths, ls, find, locate"},
    "permissions": {"title": "Permissions & Ownership", "lessons": 4, "description": "chmod, chown, ls -l, special bits"},
    "packages": {"title": "Package Management", "lessons": 4, "description": "apt, dpkg, snap, flatpak, local .deb"},
    "shell": {"title": "Shell Mastery", "lessons": 6, "description": "bash/zsh, aliases, functions, scripts"},
    "git": {"title": "Git Version Control", "lessons": 5, "description": "init, add, commit, branch, merge, remote"},
    "python_node": {"title": "Python & Node", "lessons": 5, "description": "pip, venv, npm, yarn, dependencies"},
    "docker": {"title": "Containers with Docker", "lessons": 4, "description": "images, containers, compose, networks"},
    "services": {"title": "System Services", "lessons": 4, "description": "systemctl, journalctl, service management"},
    "network": {"title": "Networking", "lessons": 4, "description": "ss, lsof, curl, dig, firewall, DNS"},
    "ai_gpu": {"title": "Local AI & GPU", "lessons": 3, "description": "ollama, llama.cpp, nvidia-smi, ROCm"},
    "sysadmin": {"title": "System Administration", "lessons": 4, "description": "disk, processes, logs, backups, users"},
}

ACHIEVEMENTS = [
    {"id": "baby_crab", "title": "Baby Crab", "description": "Complete first lesson", "unlocked": False},
    {"id": "shell_yeah", "title": "Shell Yeah!", "description": "Complete Terminal track", "unlocked": False},
    {"id": "permission_granted", "title": "Permission Granted", "description": "Complete Permissions track", "unlocked": False},
    {"id": "dependency_survivor", "title": "Dependency Survivor", "description": "Complete Packages track", "unlocked": False},
    {"id": "claws_of_steel", "title": "Claws of Steel", "description": "Complete Git track", "unlocked": False},
    {"id": "out_of_your_shell", "title": "Out of Your Shell", "description": "Complete 5 tracks", "unlocked": False},
    {"id": "certified_crustacean", "title": "Certified Crustacean", "description": "Complete all tracks + graduation", "unlocked": False},
]

__all__ = [
    "SCHOOL_TRACKS",
    "ACHIEVEMENTS",
]