import pytest
from intentshell.parser import parse, LineEditor, shell_quote

def test_tokenize_simple():
    pc = parse("git status --short")
    assert pc.first.command == "git"
    assert pc.first.arg_values == ["status", "--short"]

def test_sudo_prefix():
    pc = parse("sudo apt install foo")
    assert pc.first.sudo is True
    assert pc.first.command == "apt"
    assert pc.first.arg_values[0] == "install"

def test_quoted_args():
    pc = parse('cat "my file.txt"')
    assert pc.first.arg_values == ["my file.txt"]

def test_redirect():
    pc = parse("echo hi > out.txt")
    assert pc.first.redirects[0].op == ">"
    assert pc.first.redirects[0].target.value == "out.txt"

def test_pipe_split():
    pc = parse("ls | grep foo")
    assert len(pc.segments) == 2
    assert pc.segments[0].command == "ls"
    assert pc.segments[1].command == "grep"

def test_line_editor_replace():
    pc = parse("gti status")
    seg = pc.first
    ed = LineEditor(pc)
    ed.replace(seg.command_token, "git")
    assert ed.build() == "git status"

def test_env_prefix():
    pc = parse("FOO=1 BAR=2 mycmd --flag")
    assert pc.first.env["FOO"] == "1"
    assert pc.first.command == "mycmd"

def test_line_editor_insert():
    pc = parse("apt install foo.deb")
    ed = LineEditor(pc)
    # find foo.deb token
    tok = pc.first.args[-1]
    ed.replace(tok, "./foo.deb")
    assert "./foo.deb" in ed.build()
