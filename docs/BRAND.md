# SoftShell — Brand & Theme

**Status:** Recommended main palette — alternative themes allowed, this is the default unless superseded by later design validation.

## Official palette (2026-11-20)

| Role | Color | Hex | Usage |
|---|---|---|---|
| Primary coral | Coral | `#F54747` | Primary CTA, `./softshell` dot+slash accent, mascot highlights, errors |
| Main deep blue | Deep Blue | `#1C344F` | Headers, navigation, primary text on light, CLI hero |
| Accent blue | Accent Blue | `#3A90E2` | Links, secondary CTA, `./softshell` alternate accent, info |
| Light blue | Light Blue | `#A8C2E0` | Backgrounds, cards, muted sections, borders |
| Light neutral | Light Neutral | `#FFFDED` | Page background, light mode base, contrast for deep blue |

Approved slogan set (canonical — do not invent without approval):
- Shell shock making you crabby?
- Terminal problems making you crabby?
- Hard commands. Soft landing.
- Less syntax. More success.
- Stop fighting your terminal. Start getting shell done.
- Our software is free. The judgment is complimentary.
- No repository left behind.
- They're not happy to help. They're just exceptionally good at it.
- Helping you become the reason we go out of business.

Visual rendering: `./softshell` with dot and slash visually distinguished (e.g., dot+slash in Primary coral or Accent blue, `softshell` in Deep Blue) to foreground the origin story. Technical identifiers unchanged: package `softshell`, CLI `softshell`/`intent`, import `intentshell`.

Theme implementation:
- `src/intentshell/theme.py` exposes palette as constants and CSS variables.
- `docs/VALIDATION_REPORT.md` references this file for visual regression.
- Desktop Command Center and website hero use this palette by default.

Alternative themes (e.g., dark, high-contrast) remain allowed and must maintain accessibility contrast ratios.

See `docs/PRODUCT_BIBLE.md` Part 8.5 and `dist/SHA256SUMS` for integrity.

