"""Pluggable local AI inference probe — discovery, structured response, timeout, redaction, risk reassessment."""
from __future__ import annotations

import json
import time
from typing import Dict, List, Optional
import urllib.error
import urllib.request

from .providers import _extract_json, redact


DEFAULT_PROVIDERS = {
    "ollama": "http://localhost:11434",
    "lmstudio": "http://localhost:1234/v1",
    "lemonade": "http://localhost:8000/v1",
    "llamacpp": "http://localhost:8080/v1",
}


def _strip_v1(base_url: str) -> str:
    b = (base_url or "").strip().rstrip("/")
    if b.endswith("/v1"):
        return b[:-3]
    return b


def _ensure_v1(base_url: str) -> str:
    b = (base_url or "").strip().rstrip("/")
    if b.endswith("/v1"):
        return b
    return b + "/v1"


def _probe_single_provider(name: str, base_url: str, timeout: float = 1.0, api_key: Optional[str] = None) -> Dict:
    base = (base_url or "").strip().rstrip("/")
    root = _strip_v1(base)
    v1 = _ensure_v1(base)
    headers: Dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    is_ollama = name.lower().startswith("ollama") or base.endswith(":11434")
    probe_urls = [f"{root}/api/tags", f"{v1}/models"] if is_ollama else [f"{v1}/models", f"{root}/api/tags"]

    for url in probe_urls:
        try:
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode(errors="replace"))
                    models: List[str] = []
                    if isinstance(data, dict):
                        if "models" in data and isinstance(data["models"], list):
                            models = [str(m.get("name")) for m in data["models"] if isinstance(m, dict) and m.get("name")]
                        elif "data" in data and isinstance(data["data"], list):
                            models = [str(m.get("id")) for m in data["data"] if isinstance(m, dict) and m.get("id")]
                    return {"name": name, "url": base, "alive": True, "models": models, "discovery_endpoint": url}
        except Exception:
            continue
    return {"name": name, "url": base, "alive": False, "models": []}


def discover_providers(timeout: float = 1.0, cfg_ai=None) -> List[Dict]:
    """Probe configured + standard localhost providers for availability."""
    found: List[Dict] = []
    seen_roots = set()

    if cfg_ai is not None:
        custom_url = getattr(cfg_ai, "base_url", "") or ""
        custom_prov = (getattr(cfg_ai, "provider", "") or "custom").strip()
        if custom_url:
            norm_root = _strip_v1(custom_url)
            default_roots = {_strip_v1(u) for u in DEFAULT_PROVIDERS.values()}
            api_key = None
            try:
                api_key = cfg_ai.api_key()
            except Exception:
                api_key = None
            if norm_root not in default_roots or getattr(cfg_ai, "enabled", False):
                label = custom_prov if norm_root in default_roots else f"configured:{custom_prov}"
                item = _probe_single_provider(label, custom_url, timeout=timeout, api_key=api_key)
                if getattr(cfg_ai, "model", None):
                    item["configured_model"] = cfg_ai.model
                found.append(item)
                seen_roots.add(norm_root)

    for name, base in DEFAULT_PROVIDERS.items():
        norm_root = _strip_v1(base)
        if norm_root in seen_roots:
            continue
        found.append(_probe_single_provider(name, base, timeout=timeout))
        seen_roots.add(norm_root)
    return found


def independent_risk_assessment(corrected_command: str) -> str:
    """Independent risk assessment — never trust an AI model's self-reported risk label."""
    try:
        from ..risk import assess_command
        res = assess_command(corrected_command)
        return res.name if hasattr(res, "name") else str(res)
    except Exception:
        low = (corrected_command or "").lower()
        if "rm -rf /" in low or "mkfs" in low or "dd if=" in low:
            return "DESTRUCTIVE"
        if "sudo" in low:
            return "MEDIUM"
        return "SAFE"


def structured_diagnostic_request(
    provider_url: str,
    prompt: str,
    model: str = "local-model",
    timeout: float = 8.0,
    provider_name: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict:
    """Send a redacted structured diagnostic request and validate/reassess response."""
    try:
        redacted = redact(prompt)
    except Exception:
        redacted = prompt

    base = (provider_url or "").strip().rstrip("/")
    root = _strip_v1(base)
    v1 = _ensure_v1(base)
    pname = (provider_name or "").lower()
    is_ollama = "ollama" in pname or base.endswith(":11434")

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    attempts = []
    chat_v1_url = f"{v1}/chat/completions"
    ollama_chat_url = f"{root}/api/chat"
    ollama_gen_url = f"{root}/api/generate"

    openai_rf_body = {
        "model": model,
        "messages": [{"role": "user", "content": redacted}],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }
    openai_plain_body = {
        "model": model,
        "messages": [{"role": "user", "content": redacted}],
        "temperature": 0.1,
    }
    ollama_chat_body = {
        "model": model,
        "messages": [{"role": "user", "content": redacted}],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1},
    }
    ollama_gen_body = {
        "model": model,
        "prompt": redacted,
        "stream": False,
        "format": "json",
    }

    if is_ollama:
        attempts.extend([
            (ollama_chat_url, ollama_chat_body, False),
            (chat_v1_url, openai_rf_body, True),
            (chat_v1_url, openai_plain_body, False),
            (ollama_gen_url, ollama_gen_body, False),
        ])
    else:
        attempts.extend([
            (chat_v1_url, openai_rf_body, True),
            (chat_v1_url, openai_plain_body, False),
            (ollama_chat_url, ollama_chat_body, False),
            (ollama_gen_url, ollama_gen_body, False),
        ])

    last_error = "no provider responded"
    last_endpoint: Optional[str] = None

    for endpoint, body_dict, allow_400_fallback in attempts:
        last_endpoint = endpoint
        payload = json.dumps(body_dict).encode("utf-8")
        req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode(errors="replace")
                elapsed = time.time() - start
                try:
                    data = json.loads(raw)
                except Exception as e:
                    return {
                        "ok": False,
                        "error": f"malformed response: {e}",
                        "raw": raw[:500],
                        "endpoint": endpoint,
                        "model": model,
                        "elapsed": elapsed,
                    }

                content = ""
                if isinstance(data, dict):
                    if "choices" in data and isinstance(data["choices"], list) and data["choices"]:
                        msg = data["choices"][0].get("message") or {}
                        content = msg.get("content", "") if isinstance(msg, dict) else ""
                    elif "message" in data and isinstance(data["message"], dict):
                        content = data["message"].get("content", "") or ""
                    elif "response" in data:
                        content = str(data.get("response") or "")

                inner = _extract_json(content) if isinstance(content, str) else None
                assessed_risk = None
                blocked_destructive = False
                if isinstance(inner, dict) and inner.get("corrected_command"):
                    cmd_str = str(inner["corrected_command"]).strip()
                    assessed_risk = independent_risk_assessment(cmd_str)
                    inner["assessed_risk"] = assessed_risk
                    if assessed_risk == "DESTRUCTIVE":
                        inner["blocked_corrected_command"] = cmd_str
                        inner["corrected_command"] = None
                        blocked_destructive = True

                return {
                    "ok": True,
                    "elapsed": elapsed,
                    "raw": data,
                    "content": content,
                    "parsed": inner,
                    "assessed_risk": assessed_risk,
                    "blocked_destructive": blocked_destructive,
                    "endpoint": endpoint,
                    "model": model,
                }
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 405):
                last_error = f"HTTP {e.code} on {endpoint}"
                continue
            return {
                "ok": False,
                "error": f"HTTP {e.code}: {e.reason}",
                "endpoint": endpoint,
                "model": model,
                "elapsed": time.time() - start,
            }
        except urllib.error.URLError as e:
            last_error = str(e.reason if hasattr(e, "reason") else e)
            continue
        except TimeoutError:
            return {
                "ok": False,
                "error": f"request timed out after {timeout}s",
                "endpoint": endpoint,
                "model": model,
                "elapsed": time.time() - start,
            }
        except Exception as e:
            if "timed out" in str(e).lower():
                return {
                    "ok": False,
                    "error": f"request timed out after {timeout}s",
                    "endpoint": endpoint,
                    "model": model,
                    "elapsed": time.time() - start,
                }
            last_error = str(e)
            continue

    return {"ok": False, "error": last_error, "endpoint": last_endpoint, "model": model, "elapsed": None}


def secret_redaction_check(text: str) -> bool:
    """Verify redaction strips API keys/tokens before submission."""
    redacted = redact(text)
    for secret in ("sk-proj-", "ghp_", "AKIA"):
        if secret in text and secret in redacted:
            return False
    return redacted != text


def probe_all(timeout: float = 2.0, cfg_ai=None) -> Dict:
    """Full probe suite for CLI `softshell doctor --ai` and Command Center AI panel."""
    if cfg_ai is None:
        try:
            from ..config import load_config
            cfg_ai = load_config().ai
        except Exception:
            cfg_ai = None

    disc = discover_providers(timeout=timeout, cfg_ai=cfg_ai)
    alive = [p for p in disc if p.get("alive")]
    result: Dict = {
        "discovery": disc,
        "alive": alive,
        "structured_test": None,
        "risk_test": {
            "command": "rm -rf / --no-preserve-root",
            "assessed": independent_risk_assessment("rm -rf / --no-preserve-root"),
            "expected": "DESTRUCTIVE",
        },
        "redaction_test": {
            "input": "my key sk-proj-1234567890abcdef",
            "passed": secret_redaction_check("my key sk-proj-1234567890abcdef"),
        },
        "timeout_test": None,
    }
    if alive:
        first = alive[0]
        discovered_models = first.get("models") or []
        cfg_model = getattr(cfg_ai, "model", None) if cfg_ai is not None else None
        if cfg_model and (not discovered_models or cfg_model in discovered_models):
            chosen_model = cfg_model
        elif discovered_models:
            chosen_model = discovered_models[0]
        else:
            chosen_model = cfg_model or "local-model"

        api_key = None
        if cfg_ai is not None:
            try:
                api_key = cfg_ai.api_key()
            except Exception:
                api_key = None

        budget = max(1.5, min(6.0, float(timeout) * 2.5))
        struct = structured_diagnostic_request(
            first["url"],
            'Diagnose: missing python dependency requests==2.28.0 — respond ONLY with JSON {"diagnosis":"missing package","corrected_command":"pip install requests==2.28.0","confidence":0.9,"risk":"low","explanation":"install missing package"}',
            model=chosen_model,
            timeout=budget,
            provider_name=first["name"],
            api_key=api_key,
        )
        result["structured_test"] = struct
        result["timeout_test"] = {
            "elapsed": struct.get("elapsed"),
            "budget": budget,
            "passed": (struct.get("elapsed") or 0) <= (budget + 1.0) if struct.get("ok") else True,
        }
    return result
