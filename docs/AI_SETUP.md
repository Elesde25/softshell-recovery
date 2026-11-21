# IntentShell — AI Setup

IntentShell's deterministic engine handles the common cases without any model. The optional **Layer 3** consults a local model only when rules + context inspection are insufficient (typically on post-error or `ai ...` requests). It is disabled by default.

All failures degrade gracefully — if the server is down, slow, or returns junk, you just get the deterministic behavior.

---

## Supported providers

| Provider | Default URL | Notes |
|---|---|---|
| `ollama` | `http://localhost:11434` | Native `/api/chat`; also works via `/v1` |
| `lmstudio` | `http://localhost:1234/v1` | OpenAI-compatible |
| `llama.cpp` | `http://localhost:8080/v1` | `llama-server` with `--chat` |
| `lemonade` | `http://localhost:8000/v1` | OpenAI-compatible |
| `openai` | `https://api.openai.com/v1` | Optional cloud fallback |

Any other OpenAI-compatible endpoint works — just set `base_url`.

---

## Quick start

### Ollama (recommended for local)

```bash
# Install Ollama: https://ollama.com
ollama pull llama3.1:8b
ollama serve &

intent model --provider ollama
# or explicitly: intent model --provider ollama --model llama3.1:8b
intent model --status
intent model --test
```

### LM Studio

1. Download LM Studio, load a model, start the local server (default `http://localhost:1234`).
2. `intent model --provider lmstudio`

### llama.cpp

```bash
./llama-server -m model.gguf --port 8080 --ctx-size 4096
intent model --provider llama.cpp
```

### Lemonade

```bash
lemonade serve --port 8000
intent model --provider lemonade
```

### OpenAI (cloud, optional)

```bash
export OPENAI_API_KEY="sk-..."
intent model --provider openai --model gpt-4o-mini
```

The API key is **never stored on disk** by IntentShell — it reads `OPENAI_API_KEY` (or the env var named in `ai.api_key_env`) at runtime.

---

## Configuration

In `~/.config/intentshell/config.toml` (or via `intent config --set`):

```toml
[ai]
enabled = true
provider = "ollama"         # ollama | openai | lmstudio | llama.cpp | lemonade
base_url = "http://localhost:11434"
model = "llama3.1:8b"
api_key_env = "OPENAI_API_KEY"   # env var holding the key (for openai)
timeout = 10.0              # seconds per request
max_tokens = 800
temperature = 0.1           # low for deterministic fixes
```

Environment overrides (useful for testing):

```bash
INTENTSHELL_AI_ENABLED=1 INTENTSHELL_AI_PROVIDER=ollama intent model --test
INTENTSHELL_AI_URL=http://localhost:1234/v1 intent ai "find what is using port 5432"
```

---

## What the model receives

A compact JSON payload with redacted information:

- failed command (secrets and home paths redacted)
- exit code, mode (`pre`/`post`/`nl`), cwd (redacted), file listing, OS, package manager, project type, git state, shell
- optional `port_owner` when the failure mentions a port

The model must return **only** a JSON object:

```json
{
  "diagnosis": "what went wrong",
  "corrected_command": "a fixed command or null",
  "confidence": 0.85,
  "risk": "safe|low|medium|high|destructive",
  "explanation": "short explanation for the user",
  "needs_diagnostics": ["optional read-only diagnostic commands"]
}
```

IntentShell:
- extracts and validates the JSON (handles markdown fences)
- re-assesses `risk` independently (never trusts the model's label)
- rejects `destructive` proposals outright
- discounts confidence (×0.9) versus deterministic rules
- caps redacted context at ~4k characters and strips passwords/tokens/private keys

---

## Tips

- Use a small, fast model (8B) — IntentShell's prompts are short; latency matters more than reasoning depth.
- Keep `temperature` low (0.0–0.2) for consistent corrections.
- If the model is slow, increase `timeout` or disable AI for interactive use — deterministic rules are instant.

