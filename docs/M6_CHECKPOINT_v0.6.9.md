# SoftShell M6 Checkpoint & Notion Synchronization (`v0.6.9`)

**Date:** 2026-11-19  
**Current Version:** `0.6.9` (preserving rollback checkpoint `v0.6.8` at `c3a1566` and `v0.6.7` at `6cafb24`)  
**Milestone Gate:** **M6 active — M7 (Shell School + ShellSpeak) remains strictly on hold until explicit founder approval of M6.**

---

## 1. Automated Verification Summary

- **Pytest suite:** `258 passed, 2 skipped, 0 failed`
  - Only 2 skips are `zsh not installed` in the sandbox container (`tests/test_integration.py:76`, `tests/test_interpreter_resolution.py:262`).
  - `tests/test_scuttle_in_style.py`: `18 passed` (4-leg alternating diagonal planted-foot gait, `0 px` sand slip, swing lift, constant `GAIT_HZ = 3.0`, arrival sequence).
  - `tests/test_caffeinated_crustacean.py`: `8 passed` (`v0.6.6` `5f8c3c0` blooper sprites & 1px jitter, `0.1%` probability & eligibility controls, theatrical fictional header, `Grounds for Concern` achievement + preview isolation, Sebashian-exclusive coffee sipping + 5 mascot arrival gestures, runtime Easter-egg dispatch + non-executing `human_dependency`, backup-verified workaround migration).
- **Phase 2 validation:** `58/58 passed, 0 failed` (`python3 tests/phase2_validation.py`).

---

## 2. Release Progression (`v0.6.6` → `v0.6.9`)

| Version | Git Commit / Tag | Scope & Evidence |
|---|---|---|
| `v0.6.6` | `5f8c3c0` (`v0.6.6`) | Scuttle in Style 66×24 UTF-8 half-block pixel-art cove, 5 mascot sprites, unbuffered real-TTY rendering, narrow-pane cropping. |
| `v0.6.7` | `6cafb24` (`v0.6.7`) | Permanent interpreter resolution (`src/intentshell/runtime.py`, `shell/intentshell.{bash,zsh}`, `shell/setup-shell.sh`): `.deb` pins `/usr/bin/python3` with scoped `PYTHONPATH`; venv/source installs record validated `<share>/.python_interpreter`; Homebrew/Conda/pyenv `PATH` shadowing neutralized; non-destructive workaround detection. |
| `v0.6.8` | `c3a1566` (`v0.6.8`) | 4-leg alternating diagonal planted-foot locomotion (`plant → push → lift → reach`, `0 px` sand slip, visible lift, constant `GAIT_HZ = 3.0` decoupled from duration) + arrival choreography. Retained as rollback checkpoint (`softshell_0.6.8_all.deb` `de14815f...`). |
| `v0.6.9` | `v0.6.9` | Preserved `v0.6.6` (`5f8c3c0`) jitter as rare `0.1%` **The Caffeinated Crustacean** Sebashian blooper (`softshell entrance preview --blooper`), **Grounds for Concern** achievement + JRE lore, character-specific non-coffee arrival gestures for Crabigail/Shellvis/Clawrence/Shelly, runtime contextual Easter-egg dispatch, `softshell doctor --migrate-workarounds`, and Notion HQ synchronization. |

---

## 3. Honest Remaining M6 Acceptance Gate Items (Before M7)

1. **Native UI Illustrated Character Assets (`OPEN`):**
   - `src/intentshell/desktop/assets/` currently contains only `README.md`.
   - `qt_app.py` and `qt_components.py` (`MascotBadge`) render colored circular initials (`S`, `C`, `Sv`, `Cl`, `Sh`), and `companion.py` is a provisional Tkinter `🦀` emoji overlay (`PROVISIONAL ART`). Integrating sliced/transparent illustrated Crab Crew sprites into the Qt Command Center and Desktop Companion remains open.
2. **Founder-Host Live Verification (`NEEDS HOST VALIDATION`):**
   - Fresh interactive Bash/Zsh session on the founder's Parrot OS host after retiring the temporary `~/.bashrc` `__intentshell_python()` override (`softshell doctor --migrate-workarounds`).
   - Visual inspection & founder sign-off of the PySide6 Qt Command Center (`softshell desktop --toolkit qt`) and Desktop Companion on the host desktop.
   - Live inference test against a running local LLM server (`Ollama` / `LM Studio` / `Lemonade`) via `softshell doctor --ai` and `softshell model --test`.
