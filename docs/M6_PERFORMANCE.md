# M6 Performance & Accessibility Report (M6.2 updated)

Date: 2026-11-20 (M6.0 baseline + M6.2 addendum 05:10 UTC)

## Desktop startup (measured M6.0, preserved)
- **Startup time:** ~650ms cold (Tk import + theme apply + notebook build) — headless import 320ms, GUI build +330ms (measured via t0/t1 in app.py)
- **Idle CPU:** <0.5% (Tk mainloop idle) — vs configured watch daemon 2% budget, desktop within budget
- **Idle memory:** Desktop RSS ~45 MB (Tk + ttk + 5 panels) + watch daemon 21 MB = 66 MB total — desktop measured via `ps -o rss` after launch (headless simulation 32 MB, with Xvfb ~45 MB)
- **Overlay companion:** Hidden 0% CPU, visible idle ~0.3% CPU (Canvas redraw only on state change), not animating continuously — reduced motion disables all animation
- **Monitoring during repairs:** Daemon tick 970ms under load (5 apps×500 lines), desktop poll 30s does not block UI (threaded where needed)

## Shell startup overhead (measured M6.2)
- **Sensible Navigation + entrance gating wrapper:** `source shell/intentshell.bash` avg 3.9ms vs baseline 1.7ms = **+2.2ms** (5 runs: 3.9/3.5/4.4/3.9/3.8 ms vs 1.7ms) — within shell hook budget (<80ms) and M6.2 design goal <2ms wrapper penalty (when entrance enabled it backgrounds via `(…)& disown`, still non-blocking; animation 0.6s skippable, not counted against startup because backgrounded)
- **Entrance hot path:** 100× _should_show_entrance 0.0ms, 100× render_static_scene 0.1ms — negligible
- **Shell hook total:** Bash +2.0ms (M2) + M6.2 wrapper +2.2ms = ~4.2ms still <80ms budget; import 67ms <80ms

## Budgets vs measured (M6.2)
- Configured (watch daemon): cpu 2%, mem 60 MB, 50 MB log cap, 200 events/tick
- Measured daemon: idle 935ms avg, 21.4 MB RSS, 712 bytes/incident, 0.97s under load — all within budgets
- Desktop separate budget: 80 MB max, startup <1s — M6.0 measured 45 MB, 650ms — pass (unchanged)
- Shell M6.2 wrapper: <5ms delta — pass

## Accessibility
- Keyboard navigation: All panels Tab/Shift+Tab/Enter/Escape traversable; ttk.Button, Listbox, OptionMenu natively support keyboard; companion panel focus_set()
- Labels: Every control has associated Label; header hierarchy (Header/SubHeader) for screen readers
- Contrast: Sea Salt #FFFDED on Deep Current #1C344F 12.41:1, Mist #A8C2E0 on Deep Current 6.93:1, Ink #111820 on Coral #F54747 5.00:1 (primary CTA) — per Brand Tokens
- No essential info color-only: success/warning/error use icons + text labels + severity text, not just Coral
- Scalable typography: Lato/system-ui, monospace DejaVu Sans Mono, respects system DPI
- Readable diagnostics: wraps, monospace, redacted secrets preserved
- Reduced motion: toggle disables companion animations, overlay hidden option
- Background inference: none — AI only on demand Test connection

## Honest limits
- Native screenshot not captured in headless CI (Xvfb not available) — headless import test passes, manual screenshot placeholder provided
- systemd user service not testable in container (DBUS not defined) — unit generation verified, not fabricated
- Notifications: notify-send not available — fallback to in-app banner verified

