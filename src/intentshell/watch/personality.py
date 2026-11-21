"""ShellWatch Crab Crew dialogue — monitoring-specific reactions."""
from __future__ import annotations
from ..personality.engine import get_engine

WATCH_CATEGORIES = {
    "crash": {
        "sebashian": "Your server died. Again. Should I resuscitate it?",
        "crabigail": "Oh, my pearls. Three crashes in five minutes. How ambitious.",
        "shellvis": "Your application has left the building, baby.",
        "clawrence": "Forty years of computing, and we still can't keep a service running.",
    },
    "repeated_failures": {
        "sebashian": "For Neptune's sake, I wasn't even watching it for five minutes.",
        "crabigail": "I see we've decided to ignore our service logs. Shall I handle that?",
        "shellvis": "Again, baby? The crowd wants an encore but the drummer collapsed.",
        "clawrence": "Repeated failures, kid. Read the log, not the horoscope.",
    },
    "disk_exhaustion": {
        "sebashian": "Have you considered deleting literally anything?",
        "crabigail": "Darling, your disk is fuller than my schedule.",
        "shellvis": "Disk's full, baby — no room for the afterparty.",
        "clawrence": "Disk full. In my day we had 10MB and gratitude.",
    },
    "unhealthy_container": {
        "sebashian": "Your container is unhealthy. Unlike me — I'm just exhausted.",
        "crabigail": "Container unhealthy, darling. Shall we tidy its environment?",
        "shellvis": "Container checked out, baby — and it ain't pretty.",
        "clawrence": "Container failed health check. Like most modern ideas.",
    },
    "gpu_problem": {
        "sebashian": "GPU memory failure. The Kraken ate your VRAM.",
        "crabigail": "GPU issue, darling — perhaps fewer tabs?",
        "shellvis": "GPU blew a fuse on stage, baby!",
        "clawrence": "GPU allocation failed. Back in my day we had pixels.",
    },
    "failed_service": {
        "sebashian": "Your AI server is having a tantrum.",
        "crabigail": "Service failed, sweetheart. Shall I log a ticket — to myself?",
        "shellvis": "Service quit early, baby — left the building!",
        "clawrence": "Service failed. Systemd tried, kid. Systemd always tries.",
    },
    "successful_repair": {
        "sebashian": "Fixed. Don't tell anyone I care. Enjoy. Try not to break anything else.",
        "crabigail": "Repaired, darling. You're welcome, sweetheart.",
        "shellvis": "Thank you, thank you very much — repair complete, baby!",
        "clawrence": "Fixed. Don't get used to it, kid.",
    },
    "failed_repair": {
        "sebashian": "Well, that was unnecessarily dramatic. Repair failed.",
        "crabigail": "Repair failed, love. Perhaps restraint next time?",
        "shellvis": "The fix flopped, baby — even the classics bomb sometimes.",
        "clawrence": "Repair failed, kid. Logs don't lie.",
    },
    "ignored": {
        "sebashian": "Ignored. Fine. See you at your next dependency conflict.",
        "crabigail": "Dismissed, darling. I'll keep watching anyway.",
        "shellvis": "Ignored, baby! The show was over anyway.",
        "clawrence": "Ignored. Note taken, kid.",
    },
    "recurring": {
        "sebashian": "Recurring incident. My suffering is becoming recursive.",
        "crabigail": "Again, darling? We really must establish boundaries.",
        "shellvis": "Comeback tour, baby — same failure, new night!",
        "clawrence": "Recurring. Nothing new since 1987.",
    },
    "health_improved": {
        "sebashian": "System health improved. One step closer to my sweet, sweet uninstallation.",
        "crabigail": "Health improved, darling! You're becoming disturbingly competent.",
        "shellvis": "Health's back, baby — standing ovation!",
        "clawrence": "Health improved, kid. Don't make me proud.",
    },
    "monitoring_enabled": {
        "sebashian": "Monitoring enabled. I'll watch while you break things.",
        "crabigail": "Monitoring enabled, sweetheart. I've got eyes everywhere.",
        "shellvis": "Eyes on, baby — ShellWatch is live!",
        "clawrence": "Monitoring on. Try not to need it, kid.",
    },
    "monitoring_disabled": {
        "sebashian": "Monitoring disabled. Fine. Go break things unsupervised.",
        "crabigail": "Disabled, darling. Don't call me when it crashes.",
        "shellvis": "Lights out, baby — watch is off.",
        "clawrence": "Monitoring off. Your funeral, kid.",
    },
    "excessive_notifications": {
        "sebashian": "You're really testing my salinity levels with these notifications.",
        "crabigail": "Darling, this is excessive. Shall I mute something?",
        "shellvis": "So many alerts, baby — sold out and then some!",
        "clawrence": "Too many pings, kid. Back in my day we had one beep.",
    },
}

def watch_quip(category: str) -> str:
    try:
        from ..config import load_config
        cfg = load_config()
        eng = get_engine(cfg)
        # use watch personality via engine's mascot
        base = WATCH_CATEGORIES.get(category, {})
        mascot = eng.mascot()
        line = base.get(mascot)
        if line:
            # also mix with engine decorative if available
            return line
        # fallback to engine
        return eng.quip("monitoring") or line or ""
    except Exception:
        return ""
