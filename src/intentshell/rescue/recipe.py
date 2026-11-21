"""Recipe exporter — reproducible setup recipes."""
from __future__ import annotations
import json, time
from pathlib import Path
from .planner import RecoveryPlan

def export_recipe(plan: RecoveryPlan, dest: str | Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    recipe = {
        "version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "repo_path": plan.repo_path,
        "repo_name": plan.repo_name,
        "steps": [s.to_dict() for s in plan.steps],
        "problems": plan.problems,
        "warnings": plan.warnings,
    }
    dest.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    return dest

def load_recipe(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def recipe_is_repeatable(recipe_path: str | Path) -> bool:
    try:
        data = load_recipe(recipe_path)
        return "steps" in data and len(data["steps"]) > 0
    except Exception:
        return False
