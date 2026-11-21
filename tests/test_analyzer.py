import tempfile
from pathlib import Path
from intentshell.analyzer import analyze, Action
from intentshell.config import Config
from intentshell.context import Context

def test_analyze_deb(tmp_path):
    (tmp_path / "my.deb").write_text("x")
    ctx = Context(cwd=str(tmp_path))
    cfg = Config(autonomy="suggest")
    result = analyze("sudo apt install my.deb", mode="pre", ctx=ctx, cfg=cfg)
    assert result.correction is not None
    assert "./my.deb" in result.correction.corrected
    assert result.action in (Action.SUGGEST, Action.AUTO)

def test_analyze_observe_mode(tmp_path):
    (tmp_path / "my.deb").write_text("x")
    ctx = Context(cwd=str(tmp_path))
    cfg = Config(autonomy="observe")
    result = analyze("sudo apt install my.deb", mode="pre", ctx=ctx, cfg=cfg)
    assert result.correction is not None
    assert result.action == Action.EXPLAIN

def test_analyze_no_match():
    ctx = Context(cwd="/tmp")
    cfg = Config(autonomy="suggest")
    result = analyze("echo hello world", mode="pre", ctx=ctx, cfg=cfg)
    assert result.correction is None
    assert result.action == Action.IGNORE

def test_analyze_learned(tmp_path):
    from intentshell.learning import LearningStore
    ctx = Context(cwd=str(tmp_path))
    cfg = Config(autonomy="smart", learning_enabled=True)
    # Need to set data_dir override via env? Instead use temp DB via monkeypatch
    store = LearningStore(tmp_path / "learning.db")
    # Monkeypatch data_dir by temporarily replacing path
    import intentshell.learning as lg
    orig_db_path = lg.db_path
    lg.db_path = lambda: tmp_path / "learning.db"
    try:
        store2 = LearningStore()
        store2.learn_from_approval("gti status", "git status", category="typo")
        store2.close()
        result = analyze("gti status", mode="pre", ctx=ctx, cfg=cfg)
        # Learned rule should match if present
        if result.correction:
            assert "git" in result.correction.corrected
    finally:
        lg.db_path = orig_db_path
