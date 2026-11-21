# SoftShell v0.6.2 — M6.2 Polish (2026-11-20)

**Tag:** `v0.6.2` at `dc85ee7`
**Version triple verified:** `__init__.__version__` 0.6.2 == pyproject.toml 0.6.2 == `softshell --version` "SoftShell 0.6.2" (fixed 0.4.1 mismatch)
**Tests:** 181 collected, 180 passed + 1 skipped (M3/M4/M4.1/M5/M5.1/M6/M6.1/M6.2)
**Artifacts:** `dist/SHA256SUMS` authoritative, `dist/SHA256SUMS.bundle` 2/2 OK

## M6.2 features
- **Terminal entrance:** optional nautical ANSI/Unicode scene (palm ♣, rock ◭, wave ≈, 4 mascots, rare 5%) — src/intentshell/entrance.py, shell/intentshell.bash/.zsh backgrounded via /usr/bin/python3, skippable, disabled in noninteractive, <2ms wrapper (+2.2ms measured), entrance.enabled false default, SOFTSHELL_NO_ENTRANCE gating
- **Sensible Navigation:** `cd ...` 2-up, each extra dot +1, excessive→/ no error, literal precedence, in-shell builtin wrapper — 4/4 measured PASS
- **The Crab Shack:** first-run wizard renamed, onboarding/mascot selection hub — src/intentshell/desktop/wizard.py
- **Installation audio:** original "You've got crabs!" concept (not copyrighted AOL) — src/intentshell/assets/audio/{README.md,youve_got_crabs.txt}
- **Crab prompt:** optional "Do you need a crab?" on unhandled errors (analyzer CRAB_PROMPT, cfg.crab_prompt false default, SAFE, [Enter]/[Esc] in shell) — off by default to avoid noise

## Preservation
- M6 Desktop Command Center preserved (Tk/ttk, Change Your Shell, dashboard, Rescue/ShellWatch GUI, AI, companions)
- M6.1 hardening preserved (/usr/bin/python3 launcher, python3-tk Recommends, lazy-load)
- Concurrency/atomic approval/live AI validation preserved (re-measured ok, see M6_PRE_VALIDATION addendum)
- Visual standards: coral #F54747/navy #1C344F/blue #3A90E2 branding intact (desktop limit honest fallback preserved)

## Artifacts
- softshell_0.6.2_all.deb 165K 5aeceb84905aef93cb8891d1ead2acae96717be295a04ffcf686260556bfe17f
- softshell-0.6.2-source.zip 567K 3195b4a650604ec8203a9538853ee21c715afaf168264617050bb4d354756557
- checkpoint 247K 23b911b653da456a0d1e86d5a33555ed2b3fafb022a1a4d3242874a036acc532
- bundle: ~/softshell_0.6.2_bundle/ README + SHA256SUMS.bundle OK

## Docs updated
PRODUCT_BIBLE 8.9-8.12, ROADMAP M6.1/M6.2 + recovery, TRACKER 0.6.2, VALIDATION_REPORT M6.2 addendum, M6_PRE_VALIDATION addendum, M6_PERFORMANCE shell overhead
