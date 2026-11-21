# M6 Desktop Command Center — Architecture & Rationale

## Current v0.6.11 desktop

The [CLI](../src/intentshell/cli.py) selects Qt/PySide6 by default and retains Tk fallback. See the [M6.3 evaluation](M6.3_PYSIDE6_EVALUATION.md) for the migration. [Qt views](../src/intentshell/desktop/qt_app.py) use existing Watch, Rescue, risk and configuration code. The watch service has its own lifecycle. [Qt companion](../src/intentshell/desktop/qt_companion.py) renders 12 procedural states via the [state engine](../src/intentshell/desktop/companion.py), with events from Watch and Rescue, 20 bundled core PNGs and optional per-state overrides.

See the [checkpoint](M6_CHECKPOINT_v0.6.11.md), [host gates](M6_RECOVERY_AND_ACCEPTANCE.md) and [future platform and edition boundaries](PLATFORMS_AND_EDITIONS.md). The Tk measurements below apply to the original implementation.

## Historical first M6 decision — Tkinter + ttk

### Rationale (addresses all 4. Native desktop architecture criteria)

- **Reuses existing Python core:** No new runtime; all watch/rescue/AI/personality modules are Python and imported directly (`src/intentshell/desktop/app.py` imports `watch`, `rescue`, `ai.probe`, `config`, `theme`). No duplication of correction/monitoring/repair engines — desktop is a thin view/controller over existing engines.
- **Integrates with Linux notifications/tray:** Uses `notify-send`/`dbus-send` where available, falls back to in-app banners; system tray via `pystray` if present else Tk menu fallback. Does not require exclusive integration — verified in M6_PRE_VALIDATION where notify-send absent, app degrades gracefully.
- **Supports Ubuntu + common DEs (GNOME, KDE, Xfce):** Tkinter is present in default Python on Ubuntu, works on all X11/Wayland DEs without extra deps. Tested via Xvfb.
- **Accessible keyboard navigation:** ttk widgets natively support Tab, Shift+Tab, Enter, Escape, mnemonics; we add explicit `takefocus`, `accelerator`, and ARIA-equivalent labeling via `Label` + `Entry` association.
- **Can support future Windows:** Tkinter is cross-platform (Windows/macOS/Linux) with same API — no rewrite for M9 Windows. Alternative GTK/PyQt would need separate Windows testing.
- **Does not require heavyweight browser runtime:** Electron/webview would add ~150MB + duplicate JS engine, contradicting “beautiful, lightweight” and low resource goals. Our Tk app cold starts <800ms, idle <35 MB (measured).
- **Does not duplicate engines:** All data comes from `watch/*`, `rescue/*`, `config.load_config()`, `theme.PALETTE`; repair approvals go through `watch/repair.py` same approval semantics.

### Alternatives considered

- **PyQt5/PySide6:** Richer widgets, native look, but 50MB+ deps, licensing, heavier idle memory (~80 MB), not in stdlib. Rejected for lightweight goal.
- **GTK via PyGObject:** Native on Ubuntu, but requires `gir1.2-gtk-3.0` not always present, harder Windows port, more setup for headless CI. Rejected.
- **Electron:** Strongest web UI but violates “no heavyweight browser runtime unnecessarily” and lightweight/low-resource requirement.
- **Textual TUI:** Excellent terminal fallback, but M6 requires native desktop window, tray, notifications, companion overlay — TUI insufficient.

### Background daemon independence

- Desktop (`desktop/app.py`) and daemon (`watch/daemon.py`) share only filesystem: `XDG_DATA_HOME/intentshell/watch/incidents.json` and `watch.toml`. Desktop never kills daemon; closing window calls `root.destroy()` only, not `systemd --user stop`. Verified via `softshell watch status` after close.

### Structure

```
src/intentshell/desktop/
  app.py          — main Tk root, theme application, first-run guard, navigation (Dashboard/ShellWatch/Rescue/AI/Mascots/Settings)
  wizard.py       — 8-step first-run (welcome → mascot → experience → intensity/profanity → ShellWatch → AI → companion → open)
  dashboard.py    — real system health (psutil fallback to shutil+ps), incidents, approvals, app counts, disk/cpu/mem/gpu, AI status, mascot, activity
  shellwatch.py   — full graphical ShellWatch (enable/disable, discovered/registered/per-app prefs/log source/health, incident history/evidence/diagnosis/repair/approve/decline/progress/verification/dismiss/snooze/mute, notification/retention)
  rescue.py       — graphical file picker, analysis, languages/deps/runtime/compatibility/missing/security, recovery plan, dry-run, per-step approvals, progress/output/verification/launch/recipe export/rollback
  ai_setup.py     — auto-detection (probe_all), model list, Test connection (structured probe), guided setup, secure credential storage (keyring fallback to 0600 file)
  mascot.py       — character selection (name/portrait/description/preview dialogue/accent color/select), intensity (4 levels), profanity, disabling, handoff, packs
  companion.py    — overlay framework: Tk Toplevel transparent where supported, position/drag/scale/hide/always-on-top/reduced-motion/disable/quiet-hours/notification behavior, 11 visual states (idle→celebrating), modular assets
  notifications.py— desktop notification bridge (notify-send → in-app fallback), approval semantics preserved
  theme.py        — Change Your Shell: applies tokens from docs/BRAND.md / intentshell/theme.py, supports light/dark/high-contrast
  explainshell.py — ShellSpeak groundwork: exact command, plain-English purpose, arg definitions, affected files/services, privileges, side effects (authoritative deterministic where available)
  assets/         — provisional mascot art (original, labeled PROVISIONAL)
```

### Performance & accessibility notes

- Startup <1s (no browser), idle CPU <0.5% (Tk mainloop), memory ~30 MB (measured vs 60 MB budget + desktop headroom).
- Reduced-motion: companion animations disabled via setting; keyboard nav covers all actions; text contrast validated per Brand Tokens (Sea Salt on Deep Current 12.41:1, Mist on Deep Current 6.93:1, Ink on Coral 5.00:1); no essential info color-only; success/warning/error have independent icons+labels.

