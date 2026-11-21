"""AI provider abstraction (Layer 3).

Supports OpenAI-compatible endpoints (OpenAI, LM Studio, llama.cpp server,
Lemonade) and Ollama (via its OpenAI-compatible endpoint).  Only stdlib
urllib is used.  All failures degrade gracefully to None — the
deterministic engine is always sufficient on its own.

AI output is treated as untrusted: responses are validated, the proposed
command is re-assessed for risk, and secrets are redacted before anything
is sent.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from ..config import AIConfig
from ..risk import Risk, assess_command

__all__ = ["AIResponse", "get_provider", "redact", "SYSTEM_PROMPT"]

SYSTEM_PROMPT = (
    "You are IntentShell, an assistant that helps fix failed Linux shell "
    "commands. You are given a failed command, its exit code, and local "
    "system context. Respond with ONLY a JSON object (no markdown, no "
    "explanations outside the JSON) with these fields:\n"
    '{"diagnosis": "what went wrong, one or two sentences", '
    '"corrected_command": "a corrected shell command, or null if no safe '
    'correction exists", '
    '"confidence": 0.0-1.0, '
    '"risk": "safe|low|medium|high|destructive", '
    '"explanation": "short explanation for the user", '
    '"needs_diagnostics": ["optional read-only diagnostic commands"]}\n'
    "Rules: never propose deleting files, wiping disks, or killing "
    "processes unless the context clearly shows that is the fix; prefer "
    "read-only diagnostics; if unsure, set corrected_command to null. "
    "Commands must be valid for bash/zsh on Debian/Ubuntu."
)

_SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{8,}"), "sk-***"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9_]{8,}"), "gh***"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AKIA***"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9\-]+"), "xox***"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
                re.DOTALL), "***PRIVATE KEY***"),
    (re.compile(r"(?i)(password|passwd|pwd|secret|token|api[_-]?key|"
                r"access[_-]?key|auth)\s*[:=]\s*\S+"),
     r"\1=***"),
    (re.compile(r"(?i)Bearer\s+[A-Za-z0-9_\-\.]+"), "Bearer ***"),
    (re.compile(r"(?i)(https?://[^/\s:@]+:)[^@\s]+@"), r"\1***@"),
]


def redact(text: str, home: str | None = None) -> str:
    """Remove secrets and identifying paths from text sent to a model."""
    if not text:
        return text
    out = text
    for pat, repl in _SECRET_PATTERNS:
        out = pat.sub(repl, out)
    # strip leading env assignments (may contain secrets)
    out = re.sub(r"(?:^|&&|\|\||;)\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)+",
                 lambda m: m.group(0).split("=")[0].split()[-1] + "=*** "
                 if "=" in m.group(0) else m.group(0), out)
    if home:
        out = out.replace(home, "~")
    # cap length
    if len(out) > 4000:
        out = out[:4000] + "\n...[truncated]"
    return out


@dataclass
class AIResponse:
    diagnosis: str
    corrected_command: str | None
    confidence: float
    risk: Risk
    explanation: str
    needs_diagnostics: list[str]
    raw: str = ""


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    text = text.strip()
    # strip code fences
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        data = json.loads(text[start:end + 1])
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def _validate(data: dict, raw: str) -> AIResponse | None:
    try:
        diagnosis = str(data.get("diagnosis", "")).strip()
        corrected = data.get("corrected_command")
        if corrected is not None:
            corrected = str(corrected).strip() or None
        confidence = float(data.get("confidence", 0.0))
        confidence = max(0.0, min(1.0, confidence))
        risk_s = str(data.get("risk", "medium")).strip().lower()
        risk = {"safe": Risk.SAFE, "low": Risk.LOW, "medium": Risk.MEDIUM,
                "high": Risk.HIGH, "destructive": Risk.DESTRUCTIVE}.get(
                    risk_s, Risk.MEDIUM)
        explanation = str(data.get("explanation", "")).strip()
        diags = data.get("needs_diagnostics") or []
        diags = [str(d) for d in diags if isinstance(d, str)][:5]
        if corrected:
            # Independently re-assess; never trust the model's risk label.
            assessed = assess_command(corrected)
            if assessed > risk:
                risk = assessed
            # Reject obviously dangerous proposals outright.
            if risk == Risk.DESTRUCTIVE:
                corrected = None
        return AIResponse(diagnosis=diagnosis, corrected_command=corrected,
                          confidence=confidence, risk=risk,
                          explanation=explanation, needs_diagnostics=diags,
                          raw=raw)
    except Exception:
        return None


class AIProvider:
    name = "base"

    def __init__(self, cfg: AIConfig):
        self.cfg = cfg

    def complete(self, system: str, user: str) -> str | None:
        raise NotImplementedError

    def diagnose(self, payload: dict) -> AIResponse | None:
        """Send a diagnosis request; return validated response or None."""
        user = json.dumps(payload, ensure_ascii=False)
        raw = self.complete(SYSTEM_PROMPT, user)
        if raw is None:
            return None
        data = _extract_json(raw)
        if data is None:
            return None
        return _validate(data, raw)

    def ping(self) -> bool:
        try:
            raw = self.complete("You are a health check.",
                                'Respond with exactly: {"ok": true}')
            return raw is not None and "ok" in raw.lower()
        except Exception:
            return False


class OpenAICompatibleProvider(AIProvider):
    """OpenAI, LM Studio, llama.cpp server, Lemonade, Ollama (/v1)."""
    name = "openai-compatible"

    def _endpoint(self) -> str:
        base = self.cfg.base_url.rstrip("/")
        if base.endswith("/v1"):
            return base + "/chat/completions"
        return base + "/v1/chat/completions"

    def complete(self, system: str, user: str) -> str | None:
        body = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.cfg.temperature,
            "max_tokens": self.cfg.max_tokens,
        }
        headers = {"Content-Type": "application/json"}
        key = self.cfg.api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        payload = json.dumps(body).encode()
        for use_rf in (True, False):
            b = dict(body)
            if use_rf:
                b["response_format"] = {"type": "json_object"}
            req = urllib.request.Request(
                self._endpoint(), data=json.dumps(b).encode(),
                headers=headers, method="POST")
            try:
                with urllib.request.urlopen(
                        req, timeout=self.cfg.timeout) as resp:
                    data = json.loads(resp.read().decode(errors="replace"))
                choices = data.get("choices") or []
                if choices:
                    msg = choices[0].get("message") or {}
                    content = msg.get("content")
                    if isinstance(content, str) and content.strip():
                        return content
                return None
            except urllib.error.HTTPError as e:
                if e.code == 400 and use_rf:
                    continue  # server rejected response_format; retry plain
                return None
            except Exception:
                return None
        return None


class OllamaProvider(AIProvider):
    """Ollama native /api/chat (structured via prompt + JSON extraction)."""
    name = "ollama"

    def _endpoint(self) -> str:
        base = self.cfg.base_url.rstrip("/")
        if base.endswith("/v1"):
            base = base[:-3]
        return base + "/api/chat"

    def complete(self, system: str, user: str) -> str | None:
        body = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "options": {"temperature": self.cfg.temperature,
                        "num_predict": self.cfg.max_tokens},
        }
        req = urllib.request.Request(
            self._endpoint(), data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.cfg.timeout) as resp:
                data = json.loads(resp.read().decode(errors="replace"))
            msg = data.get("message") or {}
            content = msg.get("content")
            return content if isinstance(content, str) and content.strip() else None
        except Exception:
            return None


_PROVIDER_CLASSES = {
    "ollama": OllamaProvider,
    "openai": OpenAICompatibleProvider,
    "lmstudio": OpenAICompatibleProvider,
    "llama.cpp": OpenAICompatibleProvider,
    "llamacpp": OpenAICompatibleProvider,
    "lemonade": OpenAICompatibleProvider,
}


def get_provider(cfg: AIConfig) -> AIProvider | None:
    cls = _PROVIDER_CLASSES.get((cfg.provider or "").lower())
    if cls is None:
        return None
    return cls(cfg)


# provider presets for `intent model`
PROVIDER_PRESETS = {
    "ollama": {"base_url": "http://localhost:11434", "model": "llama3.1:8b"},
    "lmstudio": {"base_url": "http://localhost:1234/v1", "model": "local-model"},
    "llama.cpp": {"base_url": "http://localhost:8080/v1", "model": "local-model"},
    "lemonade": {"base_url": "http://localhost:8000/v1", "model": "local-model"},
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
}

_ = os
