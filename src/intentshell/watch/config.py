"""ShellWatch config — opt-in, quiet hours, rate limiting, retention, budgets."""
from __future__ import annotations
import os, time
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime

def watch_data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "intentshell" / "watch"

def watch_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "intentshell" / "watch.toml"

def pocket_crab_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "intentshell" / "pocket.toml"

@dataclass
class WatchConfig:
    enabled: bool = False
    interval_sec: int = 30
    quiet_hours_start: str | None = None  # "22:00"
    quiet_hours_end: str | None = None  # "07:00"
    rate_limit_per_app_per_hour: int = 6
    retention_days: int = 30
    max_incidents: int = 1000
    disk_threshold_pct: int = 90
    cpu_threshold_pct: int = 95
    mem_threshold_pct: int = 90
    enable_docker: bool = False
    enable_journal: bool = False
    enable_apt: bool = True
    enable_gpu: bool = False
    # Performance budgets — daemon must stay lean
    cpu_idle_budget_pct: float = 2.0  # max CPU when idle (polling with no events)
    mem_idle_budget_mb: int = 60  # max RSS when idle (MB)
    poll_interval_min_sec: int = 10  # never poll faster than this
    poll_interval_max_sec: int = 300  # backoff ceiling
    max_log_bytes: int = 50_000_000  # 50MB per log file cap before truncation warning
    max_events_per_tick: int = 200  # bound events per daemon tick
    max_adapter_time_ms: int = 5000  # per-adapter timeout
    # Health
    health_check_interval_sec: int = 60
    restart_on_failure: bool = True
    # Pocket Crab future mobile interface — disabled by default, authenticated, expiring approvals
    pocket_enabled: bool = False  # must be explicitly enabled via `softshell watch pocket enable`
    pocket_token: str | None = None  # generated on enable, stored with 0600 perms
    pocket_approval_ttl_sec: int = 600  # expiring approvals: 10 min default
    pocket_scope: str = "repair:incident"  # narrowly scoped: only incident repair approvals, not arbitrary commands

    def is_quiet_hours(self, now: datetime | None = None) -> bool:
        """Check if current time is within quiet hours."""
        if not self.quiet_hours_start or not self.quiet_hours_end:
            return False
        now = now or datetime.now()
        try:
            sh, sm = map(int, self.quiet_hours_start.split(":"))
            eh, em = map(int, self.quiet_hours_end.split(":"))
            cur = now.hour * 60 + now.minute
            start = sh * 60 + sm
            end = eh * 60 + em
            if start <= end:
                return start <= cur < end
            else:  # wraps midnight, e.g. 22:00-07:00
                return cur >= start or cur < end
        except Exception:
            return False

    def effective_interval(self) -> int:
        """Clamp interval to budgets."""
        return max(self.poll_interval_min_sec, min(self.interval_sec, self.poll_interval_max_sec))

@dataclass
class PocketApproval:
    token: str
    incident_id: str
    repair_plan_hash: str
    scope: str
    expires_at: float
    used: bool = False

    def is_expired(self) -> bool:
        return time.time() > self.expires_at

    def is_valid_for(self, incident_id: str, plan_hash: str) -> bool:
        if self.used:
            return False
        if self.is_expired():
            return False
        if self.incident_id != incident_id:
            return False
        if self.repair_plan_hash != plan_hash:
            return False
        if self.scope != "repair:incident":
            return False
        return True

def load_watch_config() -> WatchConfig:
    """Load from watch.toml if exists, else defaults. Beginner-friendly: all optional."""
    p = watch_config_path()
    cfg = WatchConfig()
    if not p.exists():
        return cfg
    try:
        # tomllib available in 3.11+
        import tomllib
        data = tomllib.loads(p.read_text(encoding="utf-8"))
        w = data.get("watch", data)
        for k, v in w.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)
    except Exception:
        pass
    return cfg

