from intentshell.context import Context
from intentshell.nl import translate

def test_nl_install_deb(tmp_path):
    (tmp_path / "app.deb").write_text("x")
    ctx = Context(cwd=str(tmp_path))
    c = translate("install that deb file", ctx)
    assert c is not None
    assert "apt install" in c.corrected

def test_nl_port():
    ctx = Context(cwd="/tmp")
    c = translate("find what is using port 5678", ctx)
    assert c is not None
    assert "5678" in c.corrected

def test_nl_extract():
    ctx = Context(cwd="/tmp")
    c = translate("extract all zip files in this directory", ctx)
    assert c is not None
    assert "unzip" in c.corrected

def test_nl_disk():
    ctx = Context(cwd="/tmp")
    c = translate("my root partition is almost full", ctx)
    assert c is not None
    assert "df" in c.corrected

def test_nl_no_match():
    ctx = Context(cwd="/tmp")
    assert translate("hello how are you", ctx) is None

def test_nl_large_files():
    ctx = Context(cwd="/tmp")
    c = translate("show me all large files", ctx)
    assert c is not None
    assert "find" in c.corrected
