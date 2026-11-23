# JOB 8 REPORT — GUI Readability, GPU Telemetry, Startup & Shutdown

**Date:** 2026-11-21
**Branch:** `arena/d5bd2294-softshell-recovery` @ `6b189b9` (1 commit, 0 tags)
**Status:** COMPLETE for code + docs + tests. **M6 REMAINS OPEN.** M7 untouched.
**Validation class:** offscreen Qt 6.12.0 under synthetic GL/EGL/xkbcommon/D-Bus shims. **Not** native GUI validation. No Ubuntu acceptance performed.

---

## 0. Preconditions — two claims in the job brief are FALSE on this branch

I must re-flag these before anything else, because the brief asks me to build on them.

### 0.1 "Historical Git recovered through v0.6.10" — **FALSE**

```
$ git rev-list --count HEAD      → 1
$ git tag | wc -l                → 0
$ git cat-file -t c3a1566        → fatal: Not a valid object name c3a1566
$ git cat-file -t b3d6f91        → fatal: Not a valid object name b3d6f91
$ git cat-file -t 9bbf83f        → fatal: Not a valid object name 9bbf83f
$ git cat-file -t 33a4098        → fatal: Not a valid object name 33a4098
```

No history was recovered. The repository is still a single squashed snapshot with no tags. Nothing about Git integrity changed since Job 6/7. This is the **sixth** independent confirmation across jobs.

### 0.2 "Job 7 backups preserved" — **FALSE**

`/home/user/softshell-job6-backup-20261122/` and the earlier `dist/checkpoints/` zip were both gone at job start. I recreated `dist/checkpoints/job6-docs-20261122.zip` (content-verified byte-identical) and refreshed it at the end of this job with the updated docs:

| | |
|---|---|
| Path | `dist/checkpoints/job6-docs-20261122.zip` |
| sha256 | `98ca65bc430e4a23…` |
| Contents | 4 docs, all `cmp`-verified MATCH against live files |
| Note | gitignored; **assume it will be gone again next job** |

Additionally, `.venv/`, all four `/tmp` stub libraries, the `/tmp` tkinter stub, and `/tmp/fakehome/.bashrc` were **all missing** again — every job begins by rebuilding the toolchain. That work is not a deliverable; it is a repeated tax caused by non-persistent sandbox state.

---

## 1. Text contrast — measured failures, not guesses

I computed WCAG 2.1 relative luminance for every token before changing anything. The shipped palette had **five real AA failures**:

| Element | Old | Ratio | Verdict | New | Ratio |
| --- | --- | ---: | --- | --- | ---: |
| Badge/link blue on card | `#3A90E2` on `#FFFFFF` | **3.35** | FAIL | `BADGE_BLUE_FG #1D4ED8` | 6.16 |
| Same on `#F8F9FB` | | **3.18** | FAIL | | |
| White on primary button | on `BRAND #F54747` | **3.57** | FAIL | `BRAND_ON #D63535` | **4.75** |
| `./` logo mark on navy | `#F54747` | **3.55** | FAIL | `BRAND_LOGO #FF7A7A` | 5.03 |
| Crab Shack cancel checkbox | white on `#F54747` | **3.57** | FAIL | white on `BRAND_ON` | 4.75 |
| `badgeMuted` fg on `#F1F5F9` | `#64748B` | 4.34 | FAIL | `MUTED #475569` | 6.92 |
| Muted body on `#F8F9FB` | `#64748B` | 4.52 | marginal | `MUTED #475569` | 7.19 |

Replacement tokens, all measured:

- `INK #172B45` — 14.31 on white, 13.58 on `#F8F9FB`, 13.06 on `#F1F5F9`
- `MUTED #475569` — 7.58 / 7.19 / 6.92
- `SIDEBAR_TEXT #FFFFFF` — 12.70 on navy
- `SIDEBAR_TEXT_2 #CBD5E1` — 8.55 on navy
- `BRAND_ON #D63535` (hover `#C42B2B` 5.63, pressed `#B01E1E` 6.88)

**Brand integrity decision.** `BRAND #F54747` is **unchanged**. It stays the accent for borders, progress fills, selected-card outlines, and mascot fallback — all non-text uses. What changed is that it is *no longer used as a text background*. `#D63535` is the nearest brand-consistent shade that clears AA; `#E03A3A` was tested and fails at 4.34. A test asserts `BRAND` *would* fail AA so a future change cannot quietly reintroduce it.

**Found by my own test, not in the brief:** the Crab Shack cancellation checkbox was white-on-`#F54747` in `qt_crabshack.py` — a real AA failure outside `qt_theme.py`. Fixed.

**Type size.** Every sub-8pt size was raised to an 8pt floor: 5× `7.5pt` in the stylesheet (badges, captions, sidebar tagline, hero sub-lines), 2× inline `7pt` in `qt_components.py`, plus the `StatCard` sub-label. `:disabled` and `:focus` rules now exist, with disabled text held at 4.5:1 rather than faded out.

---

## 2. GPU telemetry — the RX 7900 XTX was reporting nothing

`get_gpu()` returned a name-only string. On the founder's AMD host this meant the dashboard's GPU card had no numbers at all. Rewritten to a **fixed 11-key contract**: `kind, present, name, label, detail, method, utilization_pct, vram_used_mib, vram_total_mib, temp_c, power_w`.

Unavailable metrics are `None` — never absent, never the string `"None"`. Card sub-line renders, e.g.:

```
37% util · VRAM 5.0 GB/24.0 GB (21%) · 54°C
```

Verified parse of a realistic `rocm-smi` sample → `{'utilization_pct': 37.0, 'vram_used': 5131, 'vram_total': 24560, 'temp_c': 54.0, 'power_w': 96.0, 'vram_pct': 21.0}`.
Unit cases pass: `1234 MB`→1234 MiB, `1.2 GB`→1229, `512MiB`→512, `25753026560` bytes→24560, `(23.98GB)`→24556. Empty/garbage/`N/A` → all `None`, no crash.

**Two real bugs found while testing:**

1. **Used-vs-total collision.** `vram Total Used Memory (B)` matches both the "used" and "total" patterns. If total is checked first, 5 GB of used VRAM is reported as 24 GB used. The used branch must be tested first. Guarded by `test_rocm_parser_extracts_structured_metrics`, which asserts `vram_used < vram_total`.
2. **`nvidia-smi` banner leak.** The NVIDIA probe accepted any exit-0 stdout. A wrapper that prints a banner produced `GPU[0] : GPU use (%): 37 — metrics unavailable` *as the GPU name* in the card. Now the first line must be genuine CSV (contains `,`, no `[`, `]`, `=`). Covered by `test_gpu_dashboard_card_never_shows_raw_diagnostics`.

`detail` is now guaranteed single-line and ≤90 chars; the old code could pass a multi-line diagnostic block into the widget.

**Honest current state on this host:** `kind='none'`, `present=False`, `detail='No GPU detected or drivers not installed'`, all metrics `None`. Correct — there is no GPU here. The parsing is verified against fixtures; **it is not verified against real ROCm hardware.** That is a founder-host item.

---

## 3. PySide6 detection — "undefined is not 'not installed'"

The old launcher conflated three different problems into one silent Tk fallback. New module `src/intentshell/desktop/gui_deps.py` classifies:

| State | Detection | Message | Fix offered |
| --- | --- | --- | --- |
| `pyside6` | import OK | `✓ PySide6 <ver>` | — |
| Broken system lib | `ImportError` contains `libGL.so.1` etc. | "installed but a required system library is missing" | `sudo apt install libgl1` (+ siblings) |
| No module | `ModuleNotFoundError` | "not installed for this interpreter" | apt / pip / dnf, per distro |
| Neither | both fail | "no GUI can start" | instructions; CLI still works |

The distinction matters: telling someone to `pip install PySide6` when the module is present and `libGL.so.1` is missing sends them down the wrong path. There is a test asserting that path does **not** emit `pip install PySide6`.

**No silent downgrade.** When PySide6 is unusable, `desktop/app.py` prints to stderr that the Command Center needs PySide6, that the Tk fallback omits it *and* the floating companion, and only then falls back. `--toolkit qt` exits **1** with instructions instead of downgrading. `--toolkit tk` is honored silently because the user asked for it.

`softshell doctor` now reports GUI toolkit state as a first-class check — verified live in both states:

```
⚠ GUI toolkit: PySide6 present but libGL.so.1 is missing
    Fix: sudo apt install libgl1 libegl1 libxkbcommon0 libdbus-1-3
```
```
⚠ GUI toolkit: PySide6 not installed — no Command Center
    Fix: sudo apt install python3-pyside6.qtwidgets  (or: pip install PySide6)
    Only the reduced Tk interface is available (`softshell desktop --toolkit tk`).
```

---

## 4. Shutdown — three defects, one of them a live timer leak

1. **`_watch_bridge_timer` was never stopped.** Started on companion enable (4000 ms interval), and `shutdown()` did not stop it. It fired against a closing window. This is a real leak, confirmed by grep before fixing.
2. **Ctrl-C produced a traceback and could leave the companion running.** `run()` returned `app.exec()` directly; Qt blocks in C++, so Python raised `KeyboardInterrupt` unpredictably. Now: SIGINT handler → `app.quit()`, plus a 200 ms no-op watchdog timer so the interpreter can run handlers promptly, plus `_exec_clean()` which maps Ctrl-C to **exit 130** (matching the rest of the CLI) and always runs teardown in a `finally`.
3. **`shutdown()` was not idempotent.** It is now guarded and orders teardown correctly: stop all owned timers → panel background tasks → managed signal disconnects → companion. Timers stop *before* panels so a queued timeout cannot fire against half-destroyed widgets.

Tested: timers stop, repeat calls don't raise, `closeEvent` runs teardown, both fake-event-loop tests confirm exit 130 and teardown-on-error.

---

## 5. Test results

```
309 collected / 304 passed / 3 failed / 2 skipped   (77s)
phase2_validation.py: 58/58 passed (no zsh on PATH)
```

**Delta:** +28 tests in `tests/test_m613_readability_gpu_deps_shutdown.py`. Baseline was 281/276/3/2 — the failure set is **identical**, no test was deleted, skipped, or weakened.

The 3 failures are the already-classified set and are unchanged:

| Test | Cause | Product defect? |
| --- | --- | --- |
| `test_rescue.py::test_incompatible_python_version` | fixture demands `requires-python == "3.11"`; host *is* 3.11 | No — environmental |
| `test_rescue_hardening.py::test_python_incompatible_uses_real_interpreter_not_fake_venv` | same | No — environmental |
| `test_m611_artwork_and_companion.py::test_four_leg_gait_blooper_and_git_checkpoints_preserved` | asserts tags `c3a1566`/`b3d6f91`/`9bbf83f` resolve; repo has 0 tags | **No — correct behaviour.** Genuine recovery-integrity signal |

During this job that third class briefly became *four* failures: `test_cli_status_without_tkinter` failed because `/tmp/fakehome/.bashrc` had been wiped, so `doctor` correctly reported a missing shell hook. Environmental, restored, green. I mention it because it shows a wiped sandbox can masquerade as a regression.

---

## 6. Validation boundary — what this does NOT prove

- **No GUI was rendered.** Every Qt assertion ran under `QT_QPA_PLATFORM=offscreen`.
- **GL/EGL/xkbcommon/D-Bus were synthetic stubs** built with `gcc` in `/tmp/shim`. They satisfy the dynamic linker; they draw nothing and talk to no hardware.
- **`tkinter` is a stub** installed into the venv site-packages. No real Tk exists here.
- **ROCm parsing is fixture-verified against real hardware.** No AMD GPU is present.
- **Contrast ratios are arithmetic**, not perception. They are necessary, not sufficient — the founder still has to look at it.

**None of this closes an M6 acceptance gate.** It establishes deterministic logic and regression status only.

---

## 7. Founder-host items now unblocked (still unperformed)

1. Run on Ubuntu 26.10 / Wave Terminal and confirm the Command Center is actually legible — especially the 8pt badges and the `#D63535` buttons.
2. Confirm `rocm-smi` is installed and the GPU card shows utilization, VRAM, and temperature from the RX 7900 XTX.
3. Confirm the `./` mark and sidebar text are readable on the real display.
4. Confirm the window closes cleanly with no orphaned companion and no traceback on Ctrl-C.
5. Confirm the device does not exit with the companion floating over other apps.

---

## 8. Founder decisions required

1. **Accept or reject `#D63535` as the primary-button / accent-on-text shade.** `#F54747` is unchanged for decoration. This is a brand call, not a technical one — the alternative is keeping `#F54747` and violating AA.
2. **Accept `#FF7A7A` for the `./` logo mark on navy** (5.03:1) or keep `#F54747` (3.55:1, fails).
3. **Confirm the 8pt floor is acceptable** — several labels are larger than in v0.6.10.
4. **Authorize or decline Git history restoration.** Still blocked: 0 tags, 1 commit, all four SHAs absent. Unchanged from Job 6.
5. **Acknowledge that the Job 7 backups do not persist** and state where durable backups should live. I have recreated one locally; it will not survive.

---

## 9. Files changed

**Product code (6):** `qt_theme.py` (tokens, contrast, 8pt floor, disabled/focus), `qt_components.py` (`StatCard.set_sub`, always-built sub-label), `stats.py` (ROCm rewrite, CSV guard, `_gpu_metric_line`), `qt_app.py` (GPU refresh, shutdown, SIGINT/`_exec_clean`), `qt_crabshack.py` (checkbox AA, logo mark), `qt_companion.py` (hover colour), `app.py` (rewritten launcher), `cli.py` (`doctor` GUI check).
**New:** `gui_deps.py`, `tests/test_m613_readability_gpu_deps_shutdown.py`.
**Docs:** `TRACKER.md` (M6.13 section, counts 309), `DEVELOPER.md` (GUI detection, launch policy, shutdown contract, shim caveat).

No version number, tag, release package, or test assertion was changed. No PR merged. No privileged install performed.

---

## STATUS: CONTINUE

Code and tests are complete and green. **M6 remains OPEN.** Two brief preconditions were false and are re-reported above. The remaining blockers are founder-authorization (Git restoration) and founder-host verification (native GUI, ROCm, visual sign-off) — both outside what I may execute here.

---

## Job 9 follow-up — verification and handoff (2026-11-21)

The Job 8 implementation remains in the working tree. The full suite was rerun with the documented offscreen shims: **309 collected, 304 passed, 3 failed, 2 skipped** (81.32 seconds). No new failures relative to the Job 8 baseline. The three failures were identical: two Python `==3.11` fixture/environment mismatches and the absent historical-tag integrity test. An unshimmed collection attempt fails before tests because this sandbox lacks `libGL.so.1`; that is an environment limitation, not a product regression.

Job 8's palette remains in force: `BRAND_ON #D63535`, `BRAND_LOGO #FF7A7A`, and 8pt minimum. At that time no founder decision was available in the handoff context, so no approval was inferred. The subsequent Job 10 directive explicitly approves `#D63535`, `#FF7A7A`, and the 8pt floor; see `docs/JOB10_REPORT.md` for the inline audit follow-up. Contrast coverage includes shared palette tokens and Crab Shack cancellation control; the 28 new tests passed. This is arithmetic and offscreen UI verification, not native visual review of every screen. Native Ubuntu/wave-terminal acceptance remains outstanding.

GPU parser coverage passed for RX 7900 XTX fixture metrics, unavailable/missing values, unit conversion, malformed ROCm data, and the NVIDIA banner guard. This is fixture-only; no AMD GPU or ROCm host is available here. Shutdown, idempotence, owned timer cleanup, SIGINT handling, PySide6/system-library distinction, and missing-dependency instructions are covered by passing tests. Dependency diagnostics were simulated; no native Ubuntu install was performed.

A source handoff archive was created at `dist/checkpoints/softshell-job8-fixes-job9.zip`, with a manifest and `APPLY_AND_TEST.md`. It contains complete source replacements, tests and relevant documentation; it is not a package/release. Apply instructions include backups, overlay guidance and rollback. No Git history, tag, release, merge, push or privileged installation was attempted. M6 remains OPEN; M7 remains ON HOLD.

**Job 9 changed files:** Job 8 source and test files listed in the bundle manifest are unchanged by this verification run. Documentation updates: this report, `docs/TRACKER.md`, and `docs/M6_CHECKPOINT_v0.6.11.md`. Bundle metadata: `dist/checkpoints/JOB9_UBUNTU_APPLY_TEST.md` and `dist/checkpoints/softshell-job8-fixes-job9.zip` (ignored/generated; may not persist between Arena jobs).

**STATUS: CONTINUE — awaiting explicit founder color decisions and native Ubuntu verification.**

## Job 11 continuity note

The repeatable testing setup, headless dependency fix, ShellWatch recovery telemetry, and Job 11 validation limits are recorded in `docs/JOB11_REPORT.md`. The current environment's full pytest suite is blocked during collection by missing native `libGL.so.1`; do not carry forward the older 309-test count as current post-Job-11 validation.
