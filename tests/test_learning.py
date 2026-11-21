from intentshell.learning import LearningStore, generalize

def test_generalize_dot_slash():
    pat, rep = generalize("apt install foo.deb", "apt install ./foo.deb")
    assert "{arg}" in pat
    assert "./{arg}" in rep

def test_generalize_sudo():
    result = generalize("apt install foo", "sudo apt install foo")
    assert result is not None
    assert "sudo" in result[1]

def test_generalize_no_match():
    assert generalize("ls", "rm -rf /") is None

def test_store(tmp_path):
    store = LearningStore(tmp_path / "test.db")
    cid = store.record_correction(original="gti status", corrected="git status", category="typo", rule_id="command-typo", confidence=0.9, risk="safe", action="approved")
    assert cid is not None
    hist = store.history(10)
    assert len(hist) == 1
    # learned rule
    rid = store.learn_from_approval("gti status", "git status", category="typo")
    assert rid is not None
    rules = store.learned_rules()
    assert len(rules) >= 1
    # match
    match = store.match_learned("gti status")
    assert match is not None
    assert "git" in match[0]
    store.close()

def test_bump_and_disable(tmp_path):
    store = LearningStore(tmp_path / "test2.db")
    rid = store.add_learned_rule("gti status", "git status", category="typo")
    for _ in range(3):
        store.bump_rule(rid, success=False)
    rules = store.learned_rules()
    assert rules[0]["enabled"] == 0  # auto-disabled after 3 failures
    store.close()
