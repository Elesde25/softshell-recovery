from intentshell.risk import Risk, assess_command, assess_correction_text

def test_safe():
    assert assess_command("git status") == Risk.SAFE
    assert assess_command("cat foo.txt") == Risk.SAFE

def test_low():
    assert assess_command("chmod +x script.sh") == Risk.LOW
    assert assess_command("mkdir -p foo/bar") == Risk.LOW

def test_medium():
    assert assess_command("sudo apt install foo") == Risk.MEDIUM
    assert assess_command("pip3 install -r requirements.txt") == Risk.MEDIUM

def test_high():
    assert assess_command("kill 1234") == Risk.HIGH
    assert assess_command("rm -rf /tmp/foo") == Risk.HIGH

def test_destructive():
    assert assess_command("rm -rf /") == Risk.DESTRUCTIVE
    assert assess_command("mkfs.ext4 /dev/sda1") == Risk.DESTRUCTIVE
    assert assess_command("dd if=/dev/zero of=/dev/sda") == Risk.DESTRUCTIVE

def test_correction_escalation():
    r = assess_correction_text("git status", "sudo git status")
    assert r == Risk.MEDIUM

def test_correction_kill():
    r = assess_correction_text("npm start", "kill 1234")
    assert r == Risk.HIGH
