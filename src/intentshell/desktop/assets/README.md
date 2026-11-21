# SoftShell — Crab Crew Illustrated Artwork Assets

This directory (`src/intentshell/desktop/assets/`) holds SoftShell's original illustrated Crab Crew artwork and provenance manifest (`manifest.json`) used across the PySide6 Command Center, The Crab Shack onboarding wizard, and the Desktop Companion.

## Approved Reference Sheets & Bundled Cutouts (`20/20` Core Slots)

Exact founder-uploaded reference PNGs from Notion (**Crab Crew — Art Direction & Character Designs**) are preserved in `docs/reference/`:
- `docs/reference/SoftShell_Crab_Crew_Approved_Lineup.png` (`2172×724`) — Sebashian, Crabigail, Shellvis, Clawrence, and Shelly illustrated lineup.
- `docs/reference/SoftShell_Five_Mascot_Cove.png` (`1298×954`) — Five-mascot pixel-art coastal cove reference.

All **20 core character PNG assets** (`5` mascots × `4` slots) are deterministically cut out from `SoftShell_Crab_Crew_Approved_Lineup.png` via `scripts/extract_crab_crew_assets.py` (2D connected-component + enclosed pocket alpha matting with zero generative redraw and 100% interior white preservation) and verified via SHA-256 in `manifest.json`:
- `mascots/<mascot>/avatar.png` (`160×160` RGBA) — compact upper-body icon for Sidebar & Header `MascotBadge`
- `mascots/<mascot>/portrait.png` (`320×320` RGBA) — bust/portrait for Onboarding `ChoiceCard` & Welcome lineup
- `mascots/<mascot>/full.png` (`512×512` RGBA) — transparent full-body sprite for `QtCompanionWindow`, Dashboard hero, & Crab Crew roster
- `mascots/<mascot>/card.png` (`400×460` RGBA) — framed card cutout for Onboarding completion summary

## Expression State Sheets (`0/60` — Pending Dedicated Art Production)

Optional per-state pose overrides under `mascots/<mascot>/states/<state>.png` (`12` lifecycle expression states × `5` mascots = `60` optional state slots: `idle`, `noticing`, `investigating`, `waiting_approval`, `repairing`, `repair_success`, `repair_fail`, `irritated`, `sleeping`, `celebrating`, `handoff`, `overheating`) are intentionally left unpopulated (`0/60`) until bespoke multi-pose expression sheets are produced, rather than duplicating poses or substituting generic drawings. `QtCompanionWindow` renders the canonical `full.png` sprite paired with distinct state pills (`Standing by`, `Awaiting your approval`, `Side-eye engaged`, `Repair verified`, `Milestone unlocked`, etc.).

## Drop-In Override & Plain Edition Readiness

- User override path: `~/.local/share/softshell/assets/mascots/<mascot>/` (via **Command Center → Crab Crew → Load Artwork Folder…** or `softshell desktop --import-artwork <dir>`).
- Environment override: `SOFTSHELL_ARTWORK_DIR=/path/to/mascots`.
- Plain Edition toggle: `SOFTSHELL_PLAIN_UI=1` cleanly suppresses character sprites into typographic accent-bar chrome — **never** placeholder letter initials (`S`, `C`, `Sv`, `Cl`, `Sh`) and **never** generic emoji (`🦀`).
- Future Shell School graduation/lifecycle celebration animations remain reserved for **M7 (ShellSpeak & Shell School)** and optional post-release packs (**Sounds of Suffering**, **ShellGlow**, **Hall of Shame** — post-release, not M7).
