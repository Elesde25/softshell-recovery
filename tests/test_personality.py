"""Phase 3 personality engine tests — M3 required."""
import json, pathlib, tempfile, os, random
from pathlib import Path
import pytest

PROJECT = Path(__file__).parent.parent
import sys
sys.path.insert(0, str(PROJECT / "src"))

from intentshell.config import Config, load_config, save_config, MASCOTS, INTENSITIES, MASCOT_ALIASES, config_path
from intentshell.personality.engine import PersonalityEngine, CATEGORIES, COOLDOWN_N
from intentshell.personality import packs as packmod


def tmp_cfg(tmp_path, mascot="sebashian", intensity="crabby", profanity=False, enabled=True):
    cfg = Config()
    cfg.personality.mascot = mascot
    cfg.personality.intensity = intensity
    cfg.personality.profanity = profanity
    cfg.personality.enabled = enabled
    return cfg

def test_mascot_aliases():
    assert MASCOT_ALIASES["seb"] == "sebashian"
    assert MASCOT_ALIASES["crab"] == "sebashian"
    assert MASCOT_ALIASES["sebashian"] == "sebashian"
    assert MASCOT_ALIASES["abby"] == "crabigail"
    assert MASCOT_ALIASES["crabigail"] == "crabigail"
    assert MASCOT_ALIASES["vis"] == "shellvis"
    assert MASCOT_ALIASES["shellvis"] == "shellvis"
    assert MASCOT_ALIASES["claw"] == "clawrence"
    assert MASCOT_ALIASES["clawrence"] == "clawrence"

def test_builtin_counts(tmp_path=None):
    # each mascot >=100 distinct lines
    eng = PersonalityEngine(tmp_cfg(None))
    counts = eng.line_counts()
    for mid in MASCOTS:
        assert mid in counts, f"missing {mid}"
        assert counts[mid] >= 100, f"{mid} has {counts[mid]} <100"
    # verify approved lines present
    seb_data = json.loads((Path(__file__).parent.parent / "src/intentshell/personality/data/sebashian.json").read_text())
    texts = {l["text"] for cat in seb_data["categories"].values() for l in cat}
    assert "Great. Another human. Let's get you educated so I can go home." in texts
    assert "The file is RIGHT THERE." in texts
    assert "I can fix your code, but I can't fix you." in texts
    # Crabigail
    crab = json.loads((Path(__file__).parent.parent / "src/intentshell/personality/data/crabigail.json").read_text())
    texts = {l["text"] for cat in crab["categories"].values() for l in cat}
    assert "Interesting choice. Was that intentional?" in texts
    assert "Oh, thank goodness. I'll take it from here." in texts
    # Shellvis
    sh = json.loads((Path(__file__).parent.parent / "src/intentshell/personality/data/shellvis.json").read_text())
    texts = {l["text"] for cat in sh["categories"].values() for l in cat}
    assert "A little less compilation, a little more action." in texts
    assert "This town ain't big enough for two processes, baby." in texts
    # Clawrence
    cl = json.loads((Path(__file__).parent.parent / "src/intentshell/personality/data/clawrence.json").read_text())
    texts = {l["text"] for cat in cl["categories"].values() for l in cat}
    assert "Back in my day, we compiled our own dependencies." in texts
    assert "You need 847 packages to display a button?" in texts

def test_selection_and_config(tmp_path):
    # config persistence
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        try:
            cfg = load_config()
            cfg.personality.mascot = "crabigail"
            cfg.personality.intensity = "extra_salty"
            cfg.personality.profanity = True
            save_config(cfg)
            cfg2 = load_config()
            assert cfg2.personality.mascot == "crabigail"
            assert cfg2.personality.intensity == "extra_salty"
            assert cfg2.personality.profanity == True
            # alias via config set
            from intentshell.cli import _config_set
            cfg3 = load_config()
            assert _config_set(cfg3, "personality.mascot", "seb") == True
            assert cfg3.personality.mascot == "sebashian"
            assert _config_set(cfg3, "mascot", "claw") == True
            assert cfg3.personality.mascot == "clawrence"
            assert _config_set(cfg3, "personality.intensity", "professional") == True
            assert cfg3.personality.intensity == "professional"
            assert _config_set(cfg3, "personality.profanity", "false") == True
            assert cfg3.personality.profanity == False
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)

def test_contextual_dialogue():
    # each category returns non-empty for crabby
    for mid in MASCOTS:
        cfg = tmp_cfg(None, mascot=mid, intensity="crabby")
        with tempfile.TemporaryDirectory() as td:
            os.environ["XDG_CONFIG_HOME"] = td
            os.environ["XDG_DATA_HOME"] = td
            try:
                eng2 = PersonalityEngine(cfg)
                for cat in ["greeting", "typo", "permissions", "path", "dependency", "port_conflict", "git_error", "package_error", "disk_space", "ai_unavailable", "repair_success", "graduation"]:
                    q = eng2.quip(cat)
                    assert q, f"{mid}/{cat} empty for crabby"
            finally:
                os.environ.pop("XDG_CONFIG_HOME", None)
                os.environ.pop("XDG_DATA_HOME", None)

def test_intensity_professional():
    # professional should only return professional lines (neutral)
    cfg = tmp_cfg(None, mascot="sebashian", intensity="professional")
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        os.environ["XDG_DATA_HOME"] = td
        try:
            eng = PersonalityEngine(cfg)
            for _ in range(20):
                q = eng.quip("typo")
                assert q, "professional typo should return something (neutral fallback)"
            # profanity gating
            cfg2 = tmp_cfg(None, mascot="sebashian", intensity="unhinged_crustacean", profanity=False)
            eng2 = PersonalityEngine(cfg2)
            seen = set()
            for _ in range(50):
                seen.add(eng2.quip("typo"))
            assert "Goddamn typo, again. Fixed it. You're welcome. Asshole? No, I didn't say that. Out loud." not in seen
            cfg3 = tmp_cfg(None, mascot="sebashian", intensity="unhinged_crustacean", profanity=True)
            eng3 = PersonalityEngine(cfg3)
            pool = eng3._pool("sebashian", "typo")
            filtered = eng3._filter_by_intensity(pool, "unhinged_crustacean", True)
            prof_lines = [p for p in filtered if p.get("profanity")]
            assert len(prof_lines) >= 1
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

def test_profanity_toggle():
    cfg = tmp_cfg(None, profanity=False)
    eng = PersonalityEngine(cfg)
    assert not eng.profanity_allowed()
    cfg.personality.profanity = True
    eng2 = PersonalityEngine(cfg)
    assert eng2.profanity_allowed()

def test_repetition_cooldown():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        os.environ["XDG_DATA_HOME"] = td
        try:
            cfg = tmp_cfg(None, mascot="sebashian", intensity="crabby")
            cfg.personality.mascot = "sebashian"
            eng = PersonalityEngine(cfg)
            # Pick same category many times, ensure no immediate repeat within cooldown window
            # We set cooldown 8, pool for typo has 8 lines for crabby, so first 8 should be unique
            seen_recent = []
            for i in range(12):
                q = eng.quip("typo")
                seen_recent.append(q)
            # Check that first COOLDOWN_N are unique (pool size ==8)
            first = seen_recent[:COOLDOWN_N]
            assert len(set(first)) == len(first), f"Cooldown violation: {first}"
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

def test_disabled_personality():
    cfg = tmp_cfg(None, enabled=False)
    eng = PersonalityEngine(cfg)
    assert eng.quip("typo") == ""
    assert eng.greeting() == ""

def test_mascot_switch_handoff():
    cfg = tmp_cfg(None, mascot="sebashian")
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        os.environ["XDG_DATA_HOME"] = td
        try:
            eng = PersonalityEngine(cfg)
            a, b = eng.handoff("sebashian", "crabigail")
            assert isinstance(a, str) and isinstance(b, str)
            assert len(a) > 0 and len(b) > 0
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

def test_pack_validation():
    valid = {"pack_version": 1, "id": "mypack", "name": "My Pack", "lines": {"greeting": [{"text": "hi", "intensity": "crabby"}]}}
    ok, _ = packmod.validate_pack(valid)
    assert ok
    # missing field
    bad = {"pack_version": 1, "id": "bad", "lines": {}}
    ok, msg = packmod.validate_pack(bad)
    assert not ok
    # exec override rejected
    bad2 = {"pack_version": 1, "id": "bad2", "name": "Bad", "lines": {"greeting": [{"text": "hi"}]}, "exec": "rm -rf /"}
    ok, msg2 = packmod.validate_pack(bad2)
    assert not ok
    assert "override" in msg2.lower() or "technical" in msg2.lower()
    # risk override rejected
    bad3 = {"pack_version": 1, "id": "bad3", "name": "Bad", "lines": {"greeting": [{"text": "hi"}]}, "risk": "low"}
    ok, msg3 = packmod.validate_pack(bad3)
    assert not ok
    assert "override" in msg3.lower() or "technical" in msg3.lower()
    # empty lines rejected
    bad4 = {"pack_version": 1, "id": "bad4", "name": "Bad", "lines": {}}
    ok, _ = packmod.validate_pack(bad4)
    assert not ok
    # invalid intensity
    bad5 = {"pack_version": 1, "id": "bad5", "name": "Bad", "lines": {"greeting": [{"text": "hi", "intensity": "mega"}]}}
    ok, _ = packmod.validate_pack(bad5)
    assert not ok
    # too long
    bad6 = {"pack_version": 1, "id": "bad6", "name": "Bad", "lines": {"greeting": [{"text": "x"*500}]}}
    ok, _ = packmod.validate_pack(bad6)
    assert not ok

def test_pack_install_and_list(tmp_path):
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        os.environ["XDG_DATA_HOME"] = td
        try:
            import json
            pack = {"pack_version": 1, "id": "testp", "name": "TestP", "lines": {"greeting": [{"text": "pack hello", "intensity": "crabby"}]}}
            pfile = Path(td) / "pack.json"
            pfile.write_text(json.dumps(pack))
            ok, msg = packmod.install_pack(pfile)
            assert ok, msg
            packs = packmod.list_packs()
            assert any(pr["id"] == "testp" for pr in packs)
            ok, _ = packmod.install_pack(pfile)
            assert not ok
            ok, _ = packmod.install_pack(pfile, overwrite=True)
            assert ok
            ok, _ = packmod.disable_pack("testp")
            assert ok
            ok, _ = packmod.enable_pack("testp")
            assert ok
            ok, _ = packmod.remove_pack("testp")
            assert ok
            assert not any(pr["id"] == "testp" for pr in packmod.list_packs())
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

def test_separation_technical_unchanged():
    # analyzer correction must be identical regardless of personality
    from intentshell.analyzer import analyze
    from intentshell.context import Context
    ctx = Context(cwd="/tmp")
    for mascot in MASCOTS:
        for intensity in INTENSITIES:
            cfg = Config()
            cfg.personality.mascot = mascot
            cfg.personality.intensity = intensity
            cfg.personality.profanity = (intensity == "unhinged_crustacean")
            # use a deterministic correction
            r = analyze("gti status", mode="pre", ctx=ctx, cfg=cfg)
            assert r.correction is not None
            assert r.correction.corrected == "git status"
            # risk must not change
            assert r.correction.risk.name.lower() == "safe" or r.correction.risk.name.lower() in ("low", "safe")
    # also with personality disabled
    cfg = Config()
    cfg.personality.enabled = False
    r = analyze("gti status", mode="pre", ctx=ctx, cfg=cfg)
    assert r.correction.corrected == "git status"
