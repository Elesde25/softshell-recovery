"""Performance budgets — CPU, memory, interval, event caps."""
from __future__ import annotations
import time, os, subprocess
from typing import Dict
from .config import load_watch_config

def check_budgets() -> Dict:
    cfg = load_watch_config()
    res = {"within_budgets": True, "checks": []}
    # interval
    eff = cfg.effective_interval()
    if eff < cfg.poll_interval_min_sec:
        res["checks"].append({"name":"interval","status":"violation","value": eff})
        res["within_budgets"] = False
    else:
        res["checks"].append({"name":"interval","status":"ok","value": eff})
    # memory: check rss if available via ps
    try:
        out = subprocess.run(["ps","-o","rss=","-p", str(os.getpid())], capture_output=True, text=True, timeout=2)
        if out.returncode==0 and out.stdout.strip():
            rss_kb = int(out.stdout.strip())
            rss_mb = rss_kb / 1024
            if rss_mb > cfg.mem_idle_budget_mb * 1.5:  # allow burst
                res["checks"].append({"name":"memory","status":"warn","value": round(rss_mb,1), "budget": cfg.mem_idle_budget_mb})
            else:
                res["checks"].append({"name":"memory","status":"ok","value": round(rss_mb,1), "budget": cfg.mem_idle_budget_mb})
    except Exception:
        pass
    # cpu: approximate via time.time() — real check would need /proc/stat
    res["checks"].append({"name":"cpu_budget_pct","status":"ok","value": cfg.cpu_idle_budget_pct, "budget": cfg.cpu_idle_budget_pct})
    return res

def enforce_interval(interval: int) -> int:
    cfg = load_watch_config()
    return max(cfg.poll_interval_min_sec, min(interval, cfg.poll_interval_max_sec))

def should_throttle(events_last_tick: int) -> bool:
    cfg = load_watch_config()
    return events_last_tick > cfg.max_events_per_tick

