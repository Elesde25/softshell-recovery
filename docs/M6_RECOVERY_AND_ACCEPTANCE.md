# M6 recovery and acceptance

**Open as of 2026-11-21.** The private repository preserves the recovered v0.6.11 working tree at [`6b189b9547ad0910f2d8e6a390682c8fdfbc586b`](https://github.com/Elesde25/softshell-recovery/commit/6b189b9547ad0910f2d8e6a390682c8fdfbc586b). The earlier Arena export preserves original Git history locally, including `v0.6.10` at `9bbf83fafdea25842bc6d978907567469a1b6246` and earlier rollback tags. The reported `33a4098afe4326703af1fb8eb71aee14d1e10413` object and `v0.6.11` tag were absent from that history. The private recovery repository started with a single snapshot commit and no tags.

## Evidence from the recovery

| Source and conditions | Collected | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Original tagged v0.6.10 checkpoint, collection only | 266 | — | — | — |
| Recovered v0.6.11 working tree with original Git history | 281 | 274 | 5 | 2 |
| Packaged v0.6.11 source ZIP | 270 | 262 | 6 | 2 |

The full local runs used Python 3.14, offscreen Qt, an explicit source import path and an isolated home with a synthetic shell-hook marker. A clean home reproduced the hook-dependent doctor failure. The marker made the test pass in isolation. Both full runs skipped two Zsh tests because Zsh was absent. Three command-search failures passed in an isolated Git search path. Two terminal-animation failures shared by the full runs were covered by a separate PTY run in which all three selected tests passed after removing inherited `NO_COLOR`. The packaged ZIP also failed a rollback-tag test. That test passed against the recovered original Git history among the 15 targeted artwork and companion checks. Those 15 include the 11 working-tree-only companion cases.

Notion reports 270 pytest passes with no skips and 59/59 Phase 2 checks for v0.6.11. The exported Arena ledger separately reports 278 passed, one failed and two skipped for a 281-case tree. These are historical reports from other runs. A single fully green local regression run on the recovered working tree and founder-host Phase 2 evidence are still outstanding.

The earlier export supplied the v0.6.11 source ZIP, 19-image screenshot ZIP, both Debian packages and the matching checksum manifest. All four artifacts matched, and both packages identify as 0.6.11. The current export omitted those artifacts and the live Git working tree. The working tree differs from the packaged ZIP in nine shared files and includes `tests/test_m612_job4_companion.py`, which is absent from the ZIP. Arena reported 1,431 unsaved files without a per-path manifest. Changes beyond the earlier backup remain unknown. The recovered inventory contains 20/20 core art slots, 12 procedural states and 0/60 bespoke PNG overrides.

Evidence retained in the local workspace under `recovery/` includes `RECOVERY.md`, the `reports/` ledger, runbook, handoff and project state report, `artifacts/SHA256SUMS.v0.6.11`, `snapshot-differences.txt`, `artwork-verification.json`, `working-normalized-tests.log`, `release-normalized-tests.log`, `focused-tests.log`, `hook-control.log`, `path-control.log` and `pty-control.log`. Raw exports and generated packages are held outside Git. [Engineering and acceptance history](https://app.notion.com/p/41e87759731b818ba4a8c8f848d3ce68).

## Founder-host gates

Record host, build or artifact hash, shell and terminal, result and evidence. Mark each gate passed, pending, or blocked with the observed failure. Automated/offscreen results and earlier Wave approval cover their original scope.

| Gate | Outstanding evidence on Ubuntu 26.10 / Wave |
| --- | --- |
| Package and rollback | Recheck the four matching artifacts, install, confirm version, and validate upgrade, uninstall and rollback without losing configuration. Confirm working backup and restore paths. |
| Hooks and interpreter | Fresh interactive Bash and Zsh, `softshell doctor --verify-hooks`, PATH shadowing, and safe behavior when dependencies are absent. Run `softshell doctor --migrate-workarounds --dry-run` before retiring any local override. Only migrate after the packaged resolver and backup are verified. |
| Terminal and events | Normal gait, all five arrivals, blooper, resize, narrow panes, skip/interrupt and fallbacks. Verify contextual helpdesk, cybersecurity, rare success, overheating and fictional human-dependency output with normal assistance intact. |
| Desktop and artwork | Approve the 20 cutouts in Qt Command Center, the Crab Shack and companion. Test launcher, real stats, AMD detection, keyboard/accessibility, all 12 companion states driven by real Watch/Rescue events, drag/reset, mascot sync, reduced motion, quiet hours and disablement on the applicable window system. |
| Onboarding and preferences | Verify saved mascot, intensity, independent profanity consent, Family preset, AI and monitoring preferences, and preservation of TOML comments and unknown keys. |
| Live AI | Test discovery and a real inference round trip with an installed local provider. Verify privacy, redaction, failure and deterministic fallback. Keep live acceptance pending if no endpoint is available. |
| ShellWatch and Rescue | Confirm actual systemd, D-Bus and notifications, disabled state, resource limits and logs. Exercise concurrent and single-use approvals, replay rejection, crash recovery, verified repair, and rollback scoped to owned resources. |
| Regression and approval | Record one complete pytest run plus Phase 2 with Bash/Zsh, results and skip reasons. Record visual sign-off and a founder decision on the bespoke art threshold. Only explicit founder acceptance closes M6 and authorizes M7. |

The founder owns creative canon, hands-on approval and release go/no-go. Keep M7–M11 on hold until M6 sign-off. Keep repairs opt-in and privilege explicitly scoped. Keep the Arena relay paused and KDP automations untouched. A later release needs its own approval, evidence and downloadable checksummed artifacts. [HQ working agreement](https://app.notion.com/p/41e87759731b8132933ee14bdfb6927b), [Master Development Checklist](https://app.notion.com/p/41e87759731b81d98642c9c3895177ba).
