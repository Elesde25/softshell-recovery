# M6 Native Ubuntu Acceptance Checklist

Use only on the target workstation after a human launches the existing app. This checklist is evidence collection, not an authorization to repair or import. A reviewer records one of **PASS**, **FAIL**, **BLOCKED**, or **NOT TESTED** per item, with timestamp and a screenshot/log reference. Never infer a visual PASS from a headless probe. Do not include credentials, tokens, private file contents, or unrelated personal data. Do not trigger repair, install, or notification side effects during verification.

| ID | Check | Evidence / pass condition | Result |
|---|---|---|---|
| 1 | Qt startup | Command Center opens; no startup error | NOT TESTED |
| 2 | Tk startup | Explicit Tk selection opens its reduced interface | NOT TESTED |
| 3 | Command Center readability | Text, contrast, clipping, scaling reviewed at target display scale | NOT TESTED |
| 4 | Crab Shack controls | Controls visibly respond; no accidental mutation | NOT TESTED |
| 5 | Keyboard/focus | Tab order and visible focus usable throughout key views | NOT TESTED |
| 6 | Companion states | Exercise each documented 12-state cue; generated overlays labeled honestly | NOT TESTED |
| 7 | Mascot switching | Switch mascots repeatedly; correct artwork/state and no stale image | NOT TESTED |
| 8 | Artwork readiness/preview | Read-only report includes 60 slots; preview does not write | NOT TESTED |
| 9 | Explicit artwork import confirmation | Stop at preview unless a human-approved test asset and destination are available; verify no install before confirmation and no overwrite | NOT TESTED |
| 10 | Procedural fallback | Missing/corrupt/unapproved art uses fallback and is not called approved illustration | NOT TESTED |
| 11 | Reduced motion | Static state cue; no continuing animation | NOT TESTED |
| 12 | Notification center | Inspect/filter/history/acknowledge/dismiss behave without starting repair | NOT TESTED |
| 13 | Native notification/tray fallback | Observe only; validate delivery and fallback without creating sensitive payload | NOT TESTED |
| 14 | Rescue history/recovery review | Read-only history/assessment; no execution or approval | NOT TESTED |
| 15 | ShellWatch incident navigation | Navigate an existing safe sample incident; do not induce system changes | NOT TESTED |
| 16 | Shutdown/resources | Close app cleanly; timers/workers stop and no unexpected process remains | NOT TESTED |
| 17 | AMD telemetry | Compare app values with a trusted read-only RX 7900 XTX telemetry source under recorded load; units, freshness, and unavailable states agree | NOT TESTED |

A missing prerequisite is **BLOCKED**, an observed implementation violation is **FAIL**, and absence of execution/evidence is **NOT TESTED**. Record operator-provided evidence references separately; the harness never marks these manual checks passed.
