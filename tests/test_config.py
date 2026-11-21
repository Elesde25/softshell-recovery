from pathlib import Path
import tempfile, os
from intentshell.config import load_config, save_config, Config, DEFAULT_POLICIES

def test_load_defaults(tmp_path):
    cfg = load_config(tmp_path / "nonexistent.toml")
    assert cfg.autonomy == "smart"
    assert cfg.ai.enabled is False

def test_save_load_roundtrip(tmp_path):
    p = tmp_path / "cfg.toml"
    cfg = Config(autonomy="suggest", quiet=True)
    cfg.ai.enabled = True
    cfg.ai.provider = "lmstudio"
    save_config(cfg, p)
    cfg2 = load_config(p)
    assert cfg2.autonomy == "suggest"
    assert cfg2.quiet is True
    assert cfg2.ai.provider == "lmstudio"

def test_env_override(tmp_path, monkeypatch):
    p = tmp_path / "cfg.toml"
    save_config(Config(), p)
    monkeypatch.setenv("INTENTSHELL_AUTONOMY", "observe")
    cfg = load_config(p)
    assert cfg.autonomy == "observe"

def test_category_policy():
    cfg = Config(autonomy="observe")
    assert cfg.category_policy("path") == "deny"
    cfg2 = Config(autonomy="suggest")
    assert cfg2.category_policy("path") == "ask"
    cfg3 = Config(autonomy="smart")
    assert cfg3.category_policy("path") == DEFAULT_POLICIES["path"]
