import json, urllib.request, urllib.error
from unittest.mock import patch, MagicMock
from intentshell.config import AIConfig
from intentshell.ai.providers import get_provider, redact, OpenAICompatibleProvider, OllamaProvider
from intentshell.risk import Risk

def test_redact():
    assert "sk-***" in redact("key=sk-1234567890abcdef")
    assert "~" in redact("/home/testuser/foo", home="/home/testuser")
    assert "***" in redact("Bearer abc.def.ghi")

def test_openai_provider_success():
    cfg = AIConfig(enabled=True, provider="openai", base_url="http://localhost:1234/v1", model="test", timeout=1)
    provider = get_provider(cfg)
    fake_resp = {
        "choices": [{"message": {"content": json.dumps({
            "diagnosis": "typo", "corrected_command": "git status", "confidence": 0.9, "risk": "safe", "explanation": "typo"
        })}}]
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(fake_resp).encode()
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = lambda *a: False
    with patch("urllib.request.urlopen", return_value=mock_resp):
        resp = provider.diagnose({"command": "gti status", "exit_code": 127, "mode": "pre", "cwd": "/tmp", "cwd_files": [], "os": "", "package_manager": "apt", "project_type": None, "shell": "bash"})
        assert resp is not None
        assert resp.corrected_command == "git status"

def test_openai_destructive_rejected():
    cfg = AIConfig(enabled=True, provider="openai", base_url="http://localhost:1234/v1", model="test", timeout=1)
    provider = get_provider(cfg)
    fake_resp = {
        "choices": [{"message": {"content": json.dumps({
            "diagnosis": "x", "corrected_command": "rm -rf /", "confidence": 0.9, "risk": "safe", "explanation": "x"
        })}}]
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(fake_resp).encode()
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = lambda *a: False
    with patch("urllib.request.urlopen", return_value=mock_resp):
        resp = provider.diagnose({"command": "ls", "exit_code": 1, "mode": "post", "cwd": "/tmp", "cwd_files": [], "os": "", "package_manager": "apt", "project_type": None, "shell": "bash"})
        assert resp is not None
        assert resp.corrected_command is None  # destructive rejected

def test_provider_unreachable():
    cfg = AIConfig(enabled=True, provider="openai", base_url="http://localhost:1", model="test", timeout=0.1)
    provider = get_provider(cfg)
    # Should return None, not raise
    resp = provider.diagnose({"command": "ls", "exit_code": 1, "mode": "post", "cwd": "/tmp", "cwd_files": [], "os": "", "package_manager": "apt", "project_type": None, "shell": "bash"})
    assert resp is None

def test_ollama_endpoint():
    cfg = AIConfig(provider="ollama", base_url="http://localhost:11434")
    p = OllamaProvider(cfg)
    assert p._endpoint() == "http://localhost:11434/api/chat"

def test_malformed_json_handled():
    cfg = AIConfig(enabled=True, provider="openai", base_url="http://localhost:1234/v1", model="test", timeout=1)
    provider = get_provider(cfg)
    fake_resp = {"choices": [{"message": {"content": "not json at all"}}]}
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(fake_resp).encode()
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = lambda *a: False
    with patch("urllib.request.urlopen", return_value=mock_resp):
        resp = provider.diagnose({"command": "ls", "exit_code": 1, "mode": "post", "cwd": "/tmp", "cwd_files": [], "os": "", "package_manager": "apt", "project_type": None, "shell": "bash"})
        assert resp is None
