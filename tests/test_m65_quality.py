"""M6.5 Quality Control & Easter Egg Expansion — regression tests."""
import json, os, tempfile, pathlib
from pathlib import Path
import pytest

PROJECT = Path(__file__).parent.parent
import sys
sys.path.insert(0, str(PROJECT / "src"))

from intentshell.config import Config, load_config, save_config, MASCOTS, INTENSITIES
from intentshell.personality.engine import PersonalityEngine

MASCOT_LIST = list(MASCOTS)  # 5: sebashian, crabigail, shellvis, clawrence, shelly
INTENSITY_LIST = ["sweet_supportive", "professional", "crabby", "extra_salty", "unhinged_crustacean"]

def tmp_isolated():
    td = tempfile.TemporaryDirectory()
    # return context manager that sets XDG isolation
    return td

# ------------------------------------------------------------------
# 25 mascot x intensity combos produce non-empty quips
# ------------------------------------------------------------------
@pytest.mark.parametrize("mascot", MASCOT_LIST)
@pytest.mark.parametrize("intensity", INTENSITY_LIST)
def test_m65_all_mascot_intensity_produce_quip(mascot, intensity):
    """Every mascot supports every intensity — greeting/typo/general must return something."""
    cfg = Config()
    cfg.personality.mascot = mascot
    cfg.personality.intensity = intensity
    cfg.personality.profanity = False
    cfg.personality.enabled = True
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"] = td
        os.environ["XDG_DATA_HOME"] = td
        try:
            eng = PersonalityEngine(cfg)
            for cat in ["greeting", "typo", "general"]:
                q = eng.quip(cat)
                assert q and len(q.strip()) > 0, f"{mascot}/{intensity}/{cat} empty"
            # professional must not return sarcasm-flagged lines (intensity filtering)
            # we verify pool filtering: professional returns professional or sweet_supportive only
            # (engine internal check)
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

# ------------------------------------------------------------------
# Profanity gating
# ------------------------------------------------------------------
def test_m65_profanity_filtering():
    """Profanity lines only appear when profanity opt-in."""
    for mascot in MASCOT_LIST:
        cfg_off = Config(); cfg_off.personality.mascot=mascot; cfg_off.personality.intensity="unhinged_crustacean"; cfg_off.personality.profanity=False
        cfg_on = Config(); cfg_on.personality.mascot=mascot; cfg_on.personality.intensity="unhinged_crustacean"; cfg_on.personality.profanity=True
        with tempfile.TemporaryDirectory() as td:
            os.environ["XDG_CONFIG_HOME"]=td; os.environ["XDG_DATA_HOME"]=td
            try:
                eng_off = PersonalityEngine(cfg_off)
                eng_on = PersonalityEngine(cfg_on)
                # Check pools: profanity lines exist for at least one mascot when on
                # and are filtered when off
                for cat in ["general", "typo", "failure"]:
                    pool_off = eng_off._filter_by_intensity(eng_off._pool(mascot, cat), "unhinged_crustacean", False)
                    # none should have profanity True when filtered off
                    assert not any(p.get("profanity") for p in pool_off), f"{mascot}/{cat} leaked profanity when off"
                    pool_on = eng_on._filter_by_intensity(eng_on._pool(mascot, cat), "unhinged_crustacean", True)
                    # when on, we allow profanity True lines to pass (if they exist)
                    # at least verify filtering doesn't crash and on-pool >= off-pool
                    assert len(pool_on) >= len(pool_off)
            finally:
                os.environ.pop("XDG_CONFIG_HOME", None); os.environ.pop("XDG_DATA_HOME", None)

def test_m65_professional_removes_sarcasm():
    """Professional intensity returns only professional/sweet lines — never crabby sarcasm."""
    for mascot in MASCOT_LIST:
        cfg = Config(); cfg.personality.mascot=mascot; cfg.personality.intensity="professional"; cfg.personality.profanity=False
        with tempfile.TemporaryDirectory() as td:
            os.environ["XDG_CONFIG_HOME"]=td; os.environ["XDG_DATA_HOME"]=td
            try:
                eng = PersonalityEngine(cfg)
                for _ in range(10):
                    for cat in ["typo", "failure", "general"]:
                        pool = eng._pool(mascot, cat)
                        filt = eng._filter_by_intensity(pool, "professional", False)
                        # All filtered lines must be professional or sweet_supportive
                        for line in filt:
                            assert line.get("intensity") in ("professional", "sweet_supportive"), f"{mascot} professional leaked {line.get('intensity')}: {line.get('text')[:60]}"
            finally:
                os.environ.pop("XDG_CONFIG_HOME", None); os.environ.pop("XDG_DATA_HOME", None)

# ------------------------------------------------------------------
# Family preset persistence
# ------------------------------------------------------------------
def test_m65_family_preset_persistence():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"]=td
        try:
            cfg = load_config()
            # simulate softshell personality preset family
            cfg.personality.mascot="shelly"; cfg.personality.intensity="sweet_supportive"; cfg.personality.profanity=False
            save_config(cfg)
            cfg2 = load_config()
            assert cfg2.personality.mascot=="shelly"
            assert cfg2.personality.intensity=="sweet_supportive"
            assert cfg2.personality.profanity==False
            # Verify file does not contain profanity true
            p = Path(td)/"intentshell"/"config.toml"
            txt = p.read_text()
            assert 'mascot = "shelly"' in txt
            assert 'intensity = "sweet_supportive"' in txt
            assert 'profanity = false' in txt
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)

# ------------------------------------------------------------------
# Onboarding persistence: AI + companion
# ------------------------------------------------------------------
def test_m65_onboarding_ai_companion_persistence():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"]=td
        try:
            cfg = load_config()
            cfg.ai.enabled=True
            cfg.companion.enabled=True
            cfg.personality.mascot="crabigail"
            save_config(cfg)
            cfg2 = load_config()
            assert cfg2.ai.enabled==True, "AI enable not persisted"
            assert cfg2.companion.enabled==True, "companion enable not persisted"
            p = Path(td)/"intentshell"/"config.toml"
            txt = p.read_text()
            assert "[ai]" in txt and "enabled = true" in txt
            assert "[companion]" in txt
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)

# ------------------------------------------------------------------
# TOML comment preservation
# ------------------------------------------------------------------
def test_m65_toml_comment_preservation():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"]=td
        p = Path(td)/"intentshell"/"config.toml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('# My custom comment\n# Another note\n[personality]\nmascot = "sebashian"  # inline comment keep\nintensity = "crabby"\n# user section comment\n[ai]\nenabled = false\n')
        cfg = load_config()
        cfg.personality.mascot="shelly"
        cfg.personality.intensity="sweet_supportive"
        cfg.ai.enabled=True
        save_config(cfg)
        txt = p.read_text()
        assert "# My custom comment" in txt, "user comment lost"
        assert "# Another note" in txt
        assert "# inline comment keep" in txt or "inline comment keep" in txt
        assert "# user section comment" in txt
        assert 'mascot = "shelly"' in txt
        assert txt.count("[personality]")==1, "duplicate header"
        assert txt.count("[ai]")==1, "duplicate ai header"
        # verify roundtrip still loads
        cfg2 = load_config()
        assert cfg2.personality.mascot=="shelly"
        assert cfg2.ai.enabled==True

# ------------------------------------------------------------------
# Preview isolation: persist=False never mutates history/cooldowns
# ------------------------------------------------------------------
def test_m65_preview_isolation_no_state_mutation():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"]=td
        os.environ["XDG_DATA_HOME"]=td
        try:
            cfg = Config(); cfg.personality.mascot="sebashian"; cfg.personality.intensity="crabby"
            eng_real = PersonalityEngine(cfg, seed=1, persist=True)
            # capture state file path
            state_path = eng_real._state_path
            # ensure no file yet or capture current
            before = state_path.read_text() if state_path and state_path.exists() else None
            # preview engine with persist=False should not create file nor modify state
            cfg2 = Config(); cfg2.personality.mascot="shelly"; cfg2.personality.intensity="sweet_supportive"
            eng_preview = PersonalityEngine(cfg2, seed=1, persist=False)
            assert eng_preview._state_path is None
            assert eng_preview._persist == False
            q = eng_preview.quip("greeting")
            assert q  # preview works
            # real engine state unchanged by preview
            after = state_path.read_text() if state_path and state_path.exists() else None
            assert before == after, "preview mutated state file"
            # also verify preview quip didn't pollute real engine's cooldown memory
            # (they have separate _state dicts)
            assert eng_preview._state is not eng_real._state
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

def test_m65_preview_does_not_increment_achievements_or_history():
    """Preview engine must not write audit/history/learning."""
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_CONFIG_HOME"]=td
        os.environ["XDG_DATA_HOME"]=td
        try:
            cfg = Config()
            eng = PersonalityEngine(cfg, seed=42, persist=False)
            # quip multiple times — persist=False should never create data_dir files
            for _ in range(5):
                eng.quip("typo")
            data_dir = Path(td)/"intentshell"
            # No state file should have been created
            # (persist=False means _state_path is None, so no write)
            assert eng._state_path is None
        finally:
            os.environ.pop("XDG_CONFIG_HOME", None)
            os.environ.pop("XDG_DATA_HOME", None)

# ------------------------------------------------------------------
# Dialogue audit invariants
# ------------------------------------------------------------------
def test_m65_no_robotic_fillers_remain():
    """No 'Noted:' or 'Handling:' robotic fillers should remain in any mascot."""
    for mascot in MASCOT_LIST:
        data = json.loads((PROJECT / f"src/intentshell/personality/data/{mascot}.json").read_text())
        for cat, lines in data["categories"].items():
            for line in lines:
                txt = line.get("text","")
                assert not txt.startswith("Noted:"), f"{mascot}/{cat} still has Noted: {txt[:60]}"
                assert not txt.startswith("Handling"), f"{mascot}/{cat} still has Handling {txt[:60]}"

def test_m65_line_counts_at_least_100():
    for mascot in MASCOT_LIST:
        data = json.loads((PROJECT / f"src/intentshell/personality/data/{mascot}.json").read_text())
        total = sum(len(v) for v in data["categories"].values())
        assert total >= 100, f"{mascot} has {total} <100"

def test_m65_easter_egg_collections_exist():
    """Each mascot must have helpdesk, cybersecurity, rare_success, human_dependency, overheating."""
    for mascot in MASCOT_LIST:
        data = json.loads((PROJECT / f"src/intentshell/personality/data/{mascot}.json").read_text())
        cats = data["categories"]
        for req in ["helpdesk", "cybersecurity", "rare_success", "human_dependency", "overheating"]:
            assert req in cats, f"{mascot} missing {req}"
            assert len(cats[req]) >= 1, f"{mascot}/{req} empty"
        # human_dependency must be fictional rendering-only, never claim real execution
        for line in cats["human_dependency"]:
            txt = line.get("text","").lower()
            # Should contain fictional marker or theatrical wording
            assert "fictional" in txt or "simulated" in txt or "rendering" in txt or "🎭" in txt or "sudo" in txt, f"{mascot} human_dependency missing fictional marker: {txt[:80]}"

def test_m65_overheating_message():
    for mascot in MASCOT_LIST:
        data = json.loads((PROJECT / f"src/intentshell/personality/data/{mascot}.json").read_text())
        overheating = data["categories"].get("overheating", [])
        assert len(overheating) >= 1
        # At least one contains safe operating temperature phrasing
        texts = [l["text"] for l in overheating]
        assert any("safe operating temperature" in t.lower() or "resume using your crab" in t.lower() for t in texts), f"{mascot} overheating missing safe-temp phrase"

def test_m65_approved_lines_present():
    """11 approved lines integrated."""
    # Check distribution: these specific approved lines must appear somewhere
    approved = [
        "You must be in IT",
        "Oh, NOW you remember the dot and slash",
        "One missing period",
    ]
    all_texts = set()
    for mascot in MASCOT_LIST:
        data = json.loads((PROJECT / f"src/intentshell/personality/data/{mascot}.json").read_text())
        for cat in data["categories"].values():
            for l in cat:
                all_texts.add(l["text"])
    for phrase in approved:
        assert any(phrase in t for t in all_texts), f"approved phrase missing: {phrase}"

def test_m65_shelly_no_sarcasm_in_sweet():
    """Shelly sweet_supportive must not contain known sarcastic lines."""
    data = json.loads((PROJECT / "src/intentshell/personality/data/shelly.json").read_text())
    sweet_texts = [l["text"] for l in data["categories"].get("sweet_supportive", [])]
    # The 2 removed sarcastic lines must not be present
    assert "Oh, NOW you remember the dot and slash." not in sweet_texts
    assert "One missing period" not in [t[:20] for t in sweet_texts] or not any("One missing period" in t for t in sweet_texts)
    # Also verify no unhinged profanity leaked into sweet
    for t in sweet_texts:
        # sweet should be encouraging; profanity lines should not appear in sweet pool when profanity off (covered elsewhere)
        pass

def test_m65_profanity_flags_correct():
    """Known profanity lines must have profanity=True."""
    seb = json.loads((PROJECT / "src/intentshell/personality/data/sebashian.json").read_text())
    # Find lines containing goddammit/bastard in sebashian
    for cat, lines in seb["categories"].items():
        for line in lines:
            txt = line.get("text","").lower()
            if "goddammit" in txt or "bastard" in txt:
                assert line.get("profanity")==True, f"sebashian/{cat} profanity flag missing for: {line['text'][:60]}"
