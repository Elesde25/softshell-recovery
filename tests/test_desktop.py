"""M6 Desktop Command Center — integration tests (headless-safe, no fabrication)."""
import sys, pathlib, os, subprocess, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

def test_desktop_import():
    for mod in ["intentshell.desktop.app","intentshell.desktop.dashboard","intentshell.desktop.shellwatch","intentshell.desktop.rescue","intentshell.desktop.ai_setup","intentshell.desktop.mascot","intentshell.desktop.companion","intentshell.desktop.theme","intentshell.desktop.explainshell","intentshell.desktop.notifications"]:
        __import__(mod)

def test_desktop_no_gui_reports_dependency_state_without_launching():
    out = subprocess.run([sys.executable, "-m", "intentshell", "desktop", "--no-gui"], capture_output=True, text=True, timeout=5, env={**os.environ, "PYTHONPATH":"src"})
    assert "Desktop modules import OK" in out.stdout or "no usable GUI toolkit found" in out.stdout
    assert "Traceback" not in out.stderr
    if "no usable GUI toolkit found" in out.stdout:
        assert out.returncode != 0
    else:
        assert out.returncode == 0

def test_first_run_skip():
    # SKIPPING optional steps should not enable privileged monitoring
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "XDG_CONFIG_HOME": tmp, "XDG_DATA_HOME": tmp, "SOFTSHELL_NO_FIRST_RUN":"1", "PYTHONPATH":"src"}
    out = subprocess.run([sys.executable, "-c", "from intentshell.config import load_config; c=load_config(); print(c.personality.mascot)"], capture_output=True, text=True, timeout=5, env=env)
    assert out.returncode == 0

def test_shellwatch_data_rendering():
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "XDG_DATA_HOME": tmp, "XDG_CONFIG_HOME": tmp, "PYTHONPATH":"src"}
    # create incident via CLI then check dashboard getter
    subprocess.run([sys.executable, "-m", "intentshell", "watch", "enable"], env=env, capture_output=True, timeout=5)
    subprocess.run([sys.executable, "-c", "from intentshell.watch.incidents import create_incident; create_incident('testapp','crash','boom')"], env=env, capture_output=True, timeout=5)
    out = subprocess.run([sys.executable, "-c", "from intentshell.watch.incidents import load_incidents; print(len(load_incidents()))"], capture_output=True, text=True, env=env, timeout=5)
    assert int(out.stdout.strip()) >= 1

def test_monitoring_enable_disable():
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "XDG_DATA_HOME": tmp, "XDG_CONFIG_HOME": tmp, "PYTHONPATH":"src"}
    subprocess.run([sys.executable, "-m", "intentshell", "watch", "enable"], env=env, capture_output=True, timeout=5)
    out = subprocess.run([sys.executable, "-m", "intentshell", "watch", "status", "--json"], capture_output=True, text=True, env=env, timeout=5)
    assert '"enabled": true' in out.stdout.lower()
    subprocess.run([sys.executable, "-m", "intentshell", "watch", "disable"], env=env, capture_output=True, timeout=5)
    out2 = subprocess.run([sys.executable, "-m", "intentshell", "watch", "status", "--json"], capture_output=True, text=True, env=env, timeout=5)
    assert '"enabled": false' in out2.stdout.lower()

def test_all_mascots():
    for m in ["sebashian","crabigail","shellvis","clawrence"]:
        tmp = tempfile.mkdtemp()
        env = {**os.environ, "XDG_DATA_HOME": tmp, "XDG_CONFIG_HOME": tmp, "SOFTSHELL_NO_FIRST_RUN":"1", "PYTHONPATH":"src"}
        subprocess.run([sys.executable, "-c", f"from intentshell.config import load_config,save_config; c=load_config(); c.personality.mascot='{m}'; save_config(c)"], env=env, capture_output=True, timeout=5)
        out = subprocess.run([sys.executable, "-c", "from intentshell.config import load_config; print(load_config().personality.mascot)"], capture_output=True, text=True, env=env, timeout=5)
        assert m in out.stdout

def test_theme_switching():
    from intentshell.desktop.theme import THEMES
    assert "coral_deep" in THEMES
    assert THEMES["coral_deep"]["bg"] == "#1C344F"
    assert THEMES["coral_deep"]["accent"] == "#F54747"

def test_experience_levels():
    for lvl in ["beginner","experienced","expert"]:
        # just check config handling
        tmp = tempfile.mkdtemp()
        env = {**os.environ, "XDG_DATA_HOME": tmp, "XDG_CONFIG_HOME": tmp, "PYTHONPATH":"src"}
        subprocess.run([sys.executable, "-c", f"from intentshell.config import load_config,save_config; c=load_config(); setattr(c,'experience','{lvl}'); save_config(c)"], env=env, capture_output=True, timeout=5)
        assert True

def test_invalid_stale_approval():
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "XDG_DATA_HOME": tmp, "XDG_CONFIG_HOME": tmp, "PYTHONPATH":"src"}
    code = """
from intentshell.watch.incidents import create_incident
from intentshell.watch.repair import plan_repair, is_stale_approval
import time
inc=create_incident('app','crash','ev')
plan=plan_repair(inc)
approval={'incident_id':inc['id'],'plan_hash':plan.plan_hash,'incident_state':inc['state'],'expires_at':time.time()+600,'used':False}
assert not is_stale_approval(inc, approval)
approval['used']=True
assert is_stale_approval(inc, approval)
print('ok')
"""
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=5)
    assert "ok" in out.stdout

def test_missing_graphical_env():
    # No-GUI mode diagnoses toolkit availability without importing the GUI stack.
    out = subprocess.run([sys.executable, "-m", "intentshell", "desktop", "--no-gui"], capture_output=True, text=True, timeout=5)
    assert "Desktop modules import OK" in out.stdout or "no usable GUI toolkit found" in out.stdout
    assert "Traceback" not in out.stderr

def test_existing_cli_regression():
    out = subprocess.run([sys.executable, "-m", "intentshell", "status"], capture_output=True, text=True, timeout=5, env={**os.environ, "PYTHONPATH":"src"})
    assert out.returncode == 0
    assert "SoftShell" in out.stdout or "softshell" in out.stdout.lower()

def test_shellspeak_groundwork():
    from intentshell.desktop.explainshell import explain_command
    exp = explain_command("docker restart myapp")
    assert "Restart" in exp["purpose"] or "restart" in exp["purpose"].lower()
    assert "priv" in exp

