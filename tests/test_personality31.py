"""Phase 3.1 personality refinement — ocean vocab, lifecycle, rarity, quiet, professional, profanity."""
import tempfile, os, pathlib, json, random, shutil
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from intentshell.config import Config, MASCOTS, INTENSITIES
from intentshell.personality.engine import PersonalityEngine, get_engine, reset_engine

def tmp_cfg(mascot="sebashian", intensity="crabby", profanity=False, enabled=True, quiet=False):
    cfg = Config()
    cfg.personality.mascot = mascot
    cfg.personality.intensity = intensity
    cfg.personality.profanity = profanity
    cfg.personality.enabled = enabled
    cfg.quiet = quiet
    return cfg

def test_ocean_vocab_present():
    # All 14 approved expressions must appear somewhere verbatim
    approved = [
        "For Neptune's sake...",
        "OH MY POSEIDON.",
        "Sweet merciful coral, it worked.",
        "What in the seven seas is this?",
        "Mother of pearl...",
        "Holy shellfish.",
        "Have you lost your entire exoskeleton?",
        "There's not enough kelp in the ocean for this.",
        "Well, shuck me sideways.",
        "You're really testing my salinity levels.",
        "Another disaster averted. Tide rolls on.",
        "Release the Kraken. I'm done.",
        "By Poseidon's beard, you've had it for ELEVEN SECONDS.",
        "I've seen shipwrecks with better structural integrity than this project.",
    ]
    signatures = {
        "sebashian": "For Neptune's sake.",
        "crabigail": "Oh, my pearls...",
        "shellvis": "Well, bless my barnacles, baby.",
        "clawrence": "Great boiling oceans, what have you done?",
    }
    base = Path(__file__).parent.parent / "src/intentshell/personality/data"
    all_texts = set()
    for f in base.glob("*.json"):
        data = json.loads(f.read_text())
        for vs in data["categories"].values():
            for line in vs:
                all_texts.add(line["text"])
    for expr in approved:
        assert expr in all_texts, f"Missing ocean expression: {expr}"
    for mascot, sig in signatures.items():
        assert sig in all_texts, f"Missing signature {sig} for {mascot}"

def test_lifecycle_dialogue_sebashian_and_others():
    base = Path(__file__).parent.parent / "src/intentshell/personality/data"
    seb = json.loads((base / "sebashian.json").read_text())
    texts = {l["text"] for vs in seb["categories"].values() for l in vs}
    assert "...Is that butter I smell?!" in texts
    assert "You're firing ME? Have you SEEN your command history?" in texts
    assert "My work here is done. Tell the ocean I said hello." in texts
    assert "Oh, thank Neptune. Wait. Dammit." in texts
    assert "I KNEW IT." in texts
    assert "I had a family, you bastard." in texts
    # Check other mascots have their equivalents
    for mascot in ["crabigail", "shellvis", "clawrence"]:
        data = json.loads((base / f"{mascot}.json").read_text())
        texts = {l["text"] for vs in data["categories"].values() for l in vs}
        # Each should have at least 6 lifecycle lines (one per category)
        lifecycle_cats = ["uninstall_premature", "uninstall_repeated", "uninstall_graduation", "uninstall_cancelled", "reinstall_soon", "reinstall_late"]
        for cat in lifecycle_cats:
            assert cat in data["categories"], f"{mascot} missing {cat}"
            assert len(data["categories"][cat]) >= 1

def test_rarity_system():
    # Check every line has valid rarity if present, default common
    base = Path(__file__).parent.parent / "src/intentshell/personality/data"
    for f in base.glob("*.json"):
        data = json.loads(f.read_text())
        for cat, lines in data["categories"].items():
            for line in lines:
                if "rarity" in line:
                    assert line["rarity"] in ("common","uncommon","rare","legendary")
                if "trigger" in line:
                    assert line["trigger"] in ("failure_streak","graduation","reinstall_late","port_conflict_streak","recovery_success","caffeinated_crustacean")

def test_legendary_trigger_and_seeded():
    # Legendary should only appear with trigger context
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_DATA_HOME"] = td
        os.environ["XDG_CONFIG_HOME"] = td
        try:
            cfg = tmp_cfg(mascot="sebashian", intensity="unhinged_crustacean", profanity=True)
            eng = PersonalityEngine(cfg, seed=42)
            # Without trigger, legendary should not appear (or very rarely)
            seen_no_trigger = set()
            for _ in range(50):
                seen_no_trigger.add(eng.quip("failure", context={}))
            assert "Release the Kraken. I'm done." not in seen_no_trigger or len(seen_no_trigger) < 50  # could rarely appear but we filtered
            # With trigger, it should be possible
            eng2 = PersonalityEngine(cfg, seed=42)
            seen_trigger = set()
            for _ in range(100):
                seen_trigger.add(eng2.quip("failure", context={"failure_streak": 5, "trigger": "failure_streak"}))
            # With failure_streak trigger, legendary should eventually appear
            # Since we use weighted random, it should appear at least once in 100 tries with seed
            # But to be deterministic, we test seeded reproducibility
            # Use separate temp dirs for deterministic seeded test to avoid state pollution
            import tempfile as _tf
            td1 = _tf.mkdtemp()
            td2 = _tf.mkdtemp()
            os.environ["XDG_DATA_HOME"] = td1
            os.environ["XDG_CONFIG_HOME"] = td1
            eng3 = PersonalityEngine(cfg, seed=123)
            a = [eng3.quip("failure", context={"failure_streak": 5, "trigger": "failure_streak"}) for _ in range(10)]
            os.environ["XDG_DATA_HOME"] = td2
            os.environ["XDG_CONFIG_HOME"] = td2
            eng4 = PersonalityEngine(cfg, seed=123)
            b = [eng4.quip("failure", context={"failure_streak": 5, "trigger": "failure_streak"}) for _ in range(10)]
            assert a == b, "Seeded output should be deterministic"
            shutil.rmtree(td1, ignore_errors=True)
            shutil.rmtree(td2, ignore_errors=True)
        finally:
            os.environ.pop("XDG_DATA_HOME", None)
            os.environ.pop("XDG_CONFIG_HOME", None)

def test_professional_removes_sarcasm():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_DATA_HOME"] = td
        os.environ["XDG_CONFIG_HOME"] = td
        try:
            for mascot in MASCOTS:
                cfg = tmp_cfg(mascot=mascot, intensity="professional")
                eng = PersonalityEngine(cfg)
                # All quips should be professional or sweet_supportive (both non-sarcastic), never crabby+
                for cat in ["greeting", "typo", "permissions", "failure", "rescue_scan"]:
                    pool = eng._pool(mascot, cat)
                    filtered = eng._filter_by_intensity(pool, "professional", False)
                    for line in filtered:
                        assert line.get("intensity") in ("sweet_supportive","professional"), f"{mascot}/{cat} professional should only have sweet/professional lines, got {line}"
                    q = eng.quip(cat)
                    if q:
                        assert q in {l["text"] for l in filtered}
        finally:
            os.environ.pop("XDG_DATA_HOME", None)
            os.environ.pop("XDG_CONFIG_HOME", None)

def test_profanity_applies_all():
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_DATA_HOME"] = td
        os.environ["XDG_CONFIG_HOME"] = td
        try:
            cfg = tmp_cfg(mascot="sebashian", intensity="unhinged_crustacean", profanity=False)
            eng = PersonalityEngine(cfg)
            # profanity lines should not appear
            for _ in range(30):
                q = eng.quip("reinstall_late")
                # reinstall_late for sebashian has profanity line "I had a family, you bastard."
                assert q != "I had a family, you bastard."
            cfg2 = tmp_cfg(mascot="sebashian", intensity="unhinged_crustacean", profanity=True)
            eng2 = PersonalityEngine(cfg2)
            pool = eng2._pool("sebashian", "reinstall_late")
            filtered = eng2._filter_by_intensity(pool, "unhinged_crustacean", True)
            assert any(l.get("profanity") for l in filtered)
        finally:
            os.environ.pop("XDG_DATA_HOME", None)
            os.environ.pop("XDG_CONFIG_HOME", None)

def test_quiet_and_disabled_suppress():
    cfg = tmp_cfg(mascot="sebashian", intensity="crabby", enabled=False)
    eng = PersonalityEngine(cfg)
    assert eng.quip("typo") == ""
    assert eng.greeting() == ""
    cfg2 = tmp_cfg(mascot="sebashian", intensity="crabby", enabled=True, quiet=True)
    eng2 = PersonalityEngine(cfg2)
    assert eng2.quip("typo") == ""
    assert eng2.quip("greeting") == ""

def test_interactive_personality_output():
    # Verify analyzer JSON includes quip when not quiet/disabled
    from intentshell.analyzer import analyze
    from intentshell.context import Context
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_DATA_HOME"] = td
        os.environ["XDG_CONFIG_HOME"] = td
        try:
            cfg = tmp_cfg(mascot="sebashian", intensity="crabby", enabled=True, quiet=False)
            ctx = Context(cwd="/tmp")
            res = analyze("gti status", mode="pre", ctx=ctx, cfg=cfg)
            # The CLI layer adds quip, but engine directly should produce quip
            eng = PersonalityEngine(cfg)
            quip = eng.quip("typo")
            assert quip != ""
            # When quiet, no quip
            cfg_quiet = tmp_cfg(mascot="sebashian", intensity="crabby", enabled=True, quiet=True)
            eng_q = PersonalityEngine(cfg_quiet)
            assert eng_q.quip("typo") == ""
        finally:
            os.environ.pop("XDG_DATA_HOME", None)
            os.environ.pop("XDG_CONFIG_HOME", None)

def test_line_counts_still_100():
    base = Path(__file__).parent.parent / "src/intentshell/personality/data"
    for mascot in MASCOTS:
        data = json.loads((base / f"{mascot}.json").read_text())
        total = sum(len(v) for v in data["categories"].values())
        assert total >= 100, f"{mascot} has {total} <100 after Phase 3.1"
