# SoftShell M6 Artwork Quality & 12-State Companion Checkpoint — `v0.6.11`

> Historical implementation checkpoint. See [M6 recovery and acceptance](M6_RECOVERY_AND_ACCEPTANCE.md) for verified Git provenance, artifacts, test counts and founder gates. Rollback tags below refer to the original local Git history.

- **Date:** `2026-11-19`
- **Status:** **M6 Active / Artwork Quality & Desktop Companion Completion Checkpoint (`v0.6.11`)** — **NOT final M6 acceptance** until live-host testing and subjective visual review are completed and explicitly approved by the founder.
- **M7 Gate:** **M7 (`ShellSpeak and Shell School`) remains strictly ON HOLD.** Zero M7, Windows/macOS, or post-release (`ShellGlow`, `Sounds of Suffering`, `Hall of Shame`) work started.
- **Preserved Checkpoints (Untouched):**
  - Primary rollback checkpoint: **`v0.6.8` (`commit c3a1566`)** — verified `SHA256SUMS.v0.6.8`
  - Prior checkpoint: **`v0.6.9` (`commit b3d6f91`)** — verified `SHA256SUMS.v0.6.9`
  - Accepted development checkpoint: **`v0.6.10` (`commit 9bbf83f`)** — verified `SHA256SUMS.v0.6.10`

---

## 1. Priority 1 — Forensic Audit & Re-Extraction of All 20 Crab Crew PNGs

Original reference images remain byte-for-byte unchanged:
- `docs/reference/SoftShell_Crab_Crew_Approved_Lineup.png`: `7529671d2cee3a925512993178075f5dabb308d5d41da99196a3a5a79f869736` (`2172x724`)
- `docs/reference/SoftShell_Five_Mascot_Cove.png`: `2ee557b91e64cbf988e82726a26cf98fa1cd6f1dc7256f6de1db5cc0326fd39b` (`1298x954`)

Six concrete defects discovered during the `v0.6.10` pixel audit were fixed in `scripts/extract_crab_crew_assets.py`:
1. **Eliminated interior `alpha=0` pinholes** through Sebashian's white eye sclera (`2,130` px in `v0.6.10` -> `0` px), Crabigail's cat-eye glasses (`834` px -> `0` px), and Shelly's cream cardigan (`2,656` px -> `0` px).
2. **Cleared Crabigail's enclosed under-arm background window** (`x=752..815, y=380..456`) cleanly to `alpha=0` without punching holes elsewhere.
3. **Unclipped Sebashian's taller coffee steam wisp** above his ivory `>_` coffee mug (`steam_box` expanded to `(54, 200, 166, 342)`).
4. **Removed warm-cream paper floor-shadow washes** (`y=607..626`) and cream edge halos across all 5 characters via dark-ink leg segmentation (`luma < 118` at `y >= 588`) and background RGB decontamination.
5. **Upgraded slot compositions** (`full` `512x512` pure transparent, `portrait` `320x320` pure transparent, `avatar` `160x160` circular dual-theme medallion + accent ring, `card` `400x460` rounded gallery card) with `<12px` Lanczos speckle filtering (`0` speckles, `0` border touches, `100%` transparent corners across all 20 PNGs).
6. **Honest crop limitation recorded**: Because all 5 approved illustrations feature wide outstretched claws (`aspect 0.96–1.20`) and Sebashian holds his `>_` mug out to his side, tight zoom-in headshots sever claws or Sebashian's `>_` mug. `portrait.png` and `avatar.png` therefore frame the unclipped full character silhouette rather than shipping amputated crops; dedicated tucked-claw bust illustrations remain an optional art-production item.

---

## 2. Priority 2 & 3 — 12-State Companion Expression System & Qt Integration

- **All 12 documented states implemented in `CompanionStateEngine` (`companion.py`) + `CompanionStageWidget` & `QtCompanionWindow` (`qt_companion.py`)**:
  `idle`, `noticing`, `investigating`, `waiting_approval`, `repairing`, `repair_success`, `repair_fail`, `irritated`, `sleeping`, `celebrating`, `handoff`, and `overheating`.
- **Genuine event-driven transitions**: wired across `ShellWatchPanel` (`_approve`, `_verify`, `_dismiss`), background ShellWatch incident bridge (`MainWindow._snapshot_incidents`), `RescuePanel` (`_analyze`, `_dry`, `_run`, `_verify`, `_rollback`), mascot switching (`handoff`), repeated-failure streak counter (`>=3` -> `irritated`), quiet hours / idle timer (`sleeping`), and high incident concurrency (`overheating`).
- **Authentic per-state visuals (zero fake duplicates)**: `CompanionStageWidget` renders 12 pairwise-distinct `QPainter` state backdrops, kinetic pose transforms (bob, scan tilt, alert perk, celebratory hop, gentle sleep dim, irritate shake), and vector state prop badges (`!`, magnifying glass, lock, rotating gear, check, cross, anger mark, `zZz`, sparkles, handoff arrows, thermometer + heat waves), while automatically loading bespoke per-state PNGs (`states/<state>.png`) whenever supplied.
- **Honest art-production boundary**: `0/60` bespoke multi-pose PNG files (`5 mascots x 12 states`) are fabricated or duplicated; `manifest.json` (`expression_states_present: 0`) and `artwork_status()` (`missing_bespoke_state_illustrations: 60`) report this transparently.
- **Multi-surface Qt sync, persistence & non-blocking UI**:
  - Character switching updates Sidebar, Header `MascotBadge`, `DashboardPanel` hero art, `MascotsPanel` active button, `QtCompanionWindow`, `CrabShackDialog`, and `config.toml` simultaneously.
  - Dragged `(x, y)` companion coordinates persist in `config.toml`, clamp safely to visible screen geometry, and clear cleanly via Settings `"Reset position"`.
  - Disabled companion mode (`companion.enabled = False`), `reduced_motion`, `always_on_top`, quiet hours, neutral non-initial/non-emoji missing-art fallback, 30s-cached fast `discover_endpoints(timeout=0.15)` on Dashboard, and leak-free `MainWindow.shutdown()` / `QtCompanionWindow.shutdown()` are verified.

---

## 3. Safe Ubuntu Host Install & Founder Verification Commands

```bash
# 1. Verify v0.6.11 release checksums (v0.6.8, v0.6.9, and v0.6.10 remain preserved for rollback)
sha256sum -c SHA256SUMS.v0.6.11

# 2. Install v0.6.11 package
sudo apt install ./softshell_0.6.11_all.deb

# 3. Verify live shell hooks, PATH-shadow immunity, and 20/20 Crab Crew artwork
softshell doctor --verify-hooks
softshell desktop --verify-artwork

# 4. Preview 4-leg scuttle gait, 5 character arrival gestures, and optional Sebashian blooper
softshell entrance
softshell entrance --all-mascots --duration 1.5
softshell entrance --blooper

# 5. Launch Qt Command Center & Floating 12-State Desktop Companion
softshell desktop
softshell desktop --companion
```
