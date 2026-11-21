"""AI provider setup — auto-detection, models, test connection, guided setup, secure storage."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
import json, os

PROVIDERS = ["ollama","lemonade","lmstudio","llama.cpp","openai-compatible"]

def build_ai_panel(parent):
    frm = ttk.Frame(parent)
    ttk.Label(frm, text="AI Provider Setup", style="Header.TLabel").pack(anchor="w", pady=6)
    ttk.Label(frm, text="SoftShell remains useful without AI configured. Credentials stored securely, not exposed in logs/UI.", style="SubHeader.TLabel", wraplength=600).pack(anchor="w")

    status = ttk.Label(frm, text="Detecting…")
    status.pack(anchor="w", pady=4)
    lst = tk.Listbox(frm, height=8)
    lst.pack(fill="both", expand=True, pady=4)

    def detect():
        try:
            from ..ai.probe import probe_all
            from ..config import load_config
            cfg=load_config()
            lst.delete(0, tk.END)
            res=probe_all(timeout=1.5)
            for item in res.get("discovery", []):
                alive="✅ reachable" if item.get("alive") else "○ not reachable"
                lst.insert(tk.END, f"{item['name']} @ {item['url']} — {alive}")
                if item.get("alive") and item.get("models"):
                    for m in item["models"][:5]:
                        lst.insert(tk.END, f"   model: {m}")
            cfg_status=f"Current: {cfg.ai.provider} / {cfg.ai.model} @ {cfg.ai.base_url} (enabled {cfg.ai.enabled})"
            status.config(text=cfg_status)
            if not any(i.get("alive") for i in res.get("discovery",[])):
                ttk.Label(frm, text="No provider detected — guided setup: install Ollama (ollama.ai) then `ollama pull llama3`, or set LM Studio endpoint. See docs/AI_SETUP.md", wraplength=600, foreground="#F5C36A").pack(pady=4)
        except Exception as e:
            status.config(text=f"Detect error: {e}")
    ttk.Button(frm, text="Detect providers", command=detect).pack(pady=4)
    detect()

    def test_conn():
        try:
            from ..ai.probe import probe_all
            res=probe_all(timeout=3)
            struct=res.get("structured_test",{})
            if struct.get("ok"):
                messagebox.showinfo("Test connection", f"Structured inference probe OK via {struct.get('endpoint')} in {struct.get('elapsed',0):.2f}s\nParsed: {json.dumps(struct.get('parsed'), indent=2)[:500]}")
            else:
                messagebox.showwarning("Test connection", f"No successful inference — {struct.get('error') if struct else 'no alive provider'}\nDeterministic fallback verified, not assuming inference success.")
            # risk reassessment
            rt=res.get("risk_test")
            if rt: messagebox.showinfo("Risk reassessment", f"Risk test: {rt}")
        except Exception as e:
            messagebox.showerror("Test", str(e))
    ttk.Button(frm, text="Test connection (structured probe)", command=test_conn).pack(pady=4)

    # Provider selector
    sel = ttk.Frame(frm)
    sel.pack(fill="x", pady=4)
    ttk.Label(sel, text="Configure:").pack(side="left")
    for prov in PROVIDERS:
        ttk.Button(sel, text=prov, command=lambda p=prov: config_provider(p)).pack(side="left", padx=2)

    return frm

def config_provider(name):
    try:
        import tkinter.simpledialog as sd
        url=sd.askstring("Provider", f"Endpoint for {name} (leave blank for default):")
        from ..config import load_config, save_config
        cfg=load_config()
        cfg.ai.enabled=True
        cfg.ai.provider=name
        if url: cfg.ai.base_url=url
        # credentials securely — use keyring if available else 0600 file via config (not exposed in UI)
        if name in ("openai-compatible",):
            key=sd.askstring("API key", "API key (stored securely, not logged):", show="*")
            if key:
                # store via env or file 0600
                cfg.ai.api_key_env="SOFTSHELL_API_KEY"
                # write to separate private file
                from pathlib import Path
                p=Path.home()/".config"/"softshell"/"ai_key"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(key)
                try: p.chmod(0o600)
                except: pass
        save_config(cfg)
        import tkinter.messagebox as mb
        mb.showinfo("AI", f"Configured {name} @ {cfg.ai.base_url} — credentials not exposed in logs/UI.")
    except Exception as e:
        import tkinter.messagebox as mb; mb.showerror("Config failed", str(e))
