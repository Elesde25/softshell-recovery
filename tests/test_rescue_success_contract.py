"""Truthful aggregate success for Repository Rescue plans."""
from intentshell.rescue.executor import execute
from intentshell.rescue.planner import PlanStep, RecoveryPlan


def _plan(root):
    return RecoveryPlan(
        repo_path=str(root),
        repo_name="safe-fixture",
        problems=["exercise aggregate result"],
        warnings=[],
        steps=[
            PlanStep(1, "Safe completed step", "fixture", "test", "true", "user", "LOW", "exit 0", "return code", "none"),
            PlanStep(2, "Approval-gated step", "fixture", "test", "true", "user", "MEDIUM", "exit 0", "return code", "none"),
        ],
    )


def test_success_is_false_if_any_step_requires_approval(tmp_path):
    result = execute(_plan(tmp_path), auto_approve=False)
    assert [item["status"] for item in result["steps"]] == ["success", "requires_approval"]
    assert result["success"] is False


def test_dry_run_is_never_reported_as_completed_success(tmp_path):
    result = execute(_plan(tmp_path), dry_run=True, auto_approve=True)
    assert [item["status"] for item in result["steps"]] == ["dry_run", "dry_run"]
    assert result["success"] is False


def test_success_requires_every_planned_step_to_succeed(tmp_path):
    plan = _plan(tmp_path)
    plan.steps = plan.steps[:1]
    result = execute(plan, auto_approve=True)
    assert [item["status"] for item in result["steps"]] == ["success"]
    assert result["success"] is True
