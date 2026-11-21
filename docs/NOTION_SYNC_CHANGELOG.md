# Notion synchronization changelog

## 2026-11-21

Reconciled the 12 SoftShell HQ pages and one associated search result with the private v0.6.11 recovery snapshot and locally preserved Arena exports. The branch starts from the [recovery commit](https://github.com/Elesde25/softshell-recovery/commit/6b189b9547ad0910f2d8e6a390682c8fdfbc586b). Source and tests establish implementation and behavior. Test logs establish results for their particular environments. The founder's recorded approvals establish approved creative direction and prior host observations. Page edit dates help trace changes and do not determine which evidence wins.

- Updated the [Product Bible](PRODUCT_BIBLE.md), [roadmap](ROADMAP.md), [tracker](TRACKER.md) and [limitations](LIMITATIONS.md) with the active M6 gate, future scope and unresolved checks.
- Added the [Crab Crew art and character guide](CRAB_CREW.md) and reconciled the [brand guide](BRAND.md) with the current palette and preserved reference images. Kept launch copy and blog drafts linked to Notion.
- Updated [desktop architecture](M6_ARCHITECTURE.md) to reflect the Qt migration, and documented [platform and edition plans](PLATFORMS_AND_EDITIONS.md). The recovered Linux implementation and future platform plans have distinct evidence. Plain is approved in principle. Headless remains a proposal.
- Added [recovery and acceptance](M6_RECOVERY_AND_ACCEPTANCE.md) and cross-linked the historical [v0.6.11 checkpoint](M6_CHECKPOINT_v0.6.11.md). Recorded the absent Arena commit and tag, packaged-versus-working-tree distinction, measured local runs and founder gates.
- Preserved current art, application code, tests and packaging. The older Tk-first decision, reports of clean Arena test runs, and older artwork backlog describe their original checkpoints.

### Source register

Dates are Notion last-edited dates in UTC.

| Notion page | Date | Material reviewed |
| --- | --- | --- |
| [SoftShell — Project Headquarters](https://app.notion.com/p/41e87759731b8132933ee14bdfb6927b?pvs=204) | 2026-11-21 | Governance and reported checkpoint |
| [SoftShell Editions — Shared Core, Plain & Headless](https://app.notion.com/p/41e87759731b814abbabe4e3480f5633?pvs=204) | 2026-11-20 | Shared core and edition decisions |
| [Engineering — Releases, Bugs & Acceptance Gates](https://app.notion.com/p/41e87759731b818ba4a8c8f848d3ce68?pvs=204) | 2026-11-21 | Acceptance and historical release evidence |
| [Crab Crew — Art Direction & Character Designs](https://app.notion.com/p/41e87759731b81ca82e3dcb6b5a0f4a3?pvs=204) | 2026-11-21 | Illustrated and terminal references, cutout and companion scope |
| [Master Development Checklist](https://app.notion.com/p/41e87759731b81d98642c9c3895177ba?pvs=204) | 2026-11-21 | Engineering gates and backlog |
| [Brand, Marketing & Founder's Blog](https://app.notion.com/p/41e87759731b8171be63d546327d9f5c?pvs=204) | 2026-11-20 | Brand, copy and founder blog draft |
| [Crab Crew — Creative Backlog & Lore](https://app.notion.com/p/41e87759731b8137baa4eb45a6b56039?pvs=204) | 2026-11-21 | Lore and candidate work |
| [Product Bible — Vision, Features & Roadmap](https://app.notion.com/p/41e87759731b81dd9df2ed7ecfe3fbb1?pvs=204) | 2026-11-20 | Product vision and milestones |
| [The Kingdom, the Keys, and the Crab — Intro Story](https://app.notion.com/p/41e87759731b816e8073e462dd4669e0?pvs=204) | 2026-11-20 | Origin story and draft launch copy |
| [Cross-Platform Support — Shells & Native OS Functionality](https://app.notion.com/p/41e87759731b8195b9aeefd563af6aa3?pvs=204) | 2026-11-20 | Approved core brand palette and proposed mascot accents |
| [Official Color Palette & Visual Identity](https://app.notion.com/p/41e87759731b8141a9fbf3fa77ac6169?pvs=204) | 2026-11-20 | Five personalities and consent controls |
| [Crab Crew — Character Bible & Easter Eggs](https://app.notion.com/p/41e87759731b8178a555e3b763c0aec9?pvs=204) | 2026-11-20 | Inner Orbit handoff. Read for scope and excluded from SoftShell requirements. |
| [Current handoff & technical context](https://app.notion.com/p/41e87759731b81cf8e94f79db6639588?pvs=204) | 2026-11-20 | undefined |

### Founder decisions still open

- Sign off on M6 after the host and visual gates, or record remaining blockers. Decide whether procedural companion visuals are sufficient for M6 or bespoke poses are required.
- Confirm the actual local AI provider, if available, for live acceptance. Record outstanding provider validation if none is installed.
- Confirm future OS version and shell support, edition names and installer choices, whether to approve Headless, distribution/pricing/licensing terms, asset rights, and the eventual public release decision. The repository currently carries an MIT license. Draft marketing claims do not decide future terms.
