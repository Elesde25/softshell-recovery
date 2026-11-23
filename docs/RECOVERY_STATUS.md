# SoftShell — Recovery Status & Integrity Record

- **Recorded:** 2026-11-21
- **Applies to:** snapshot commit `6b189b9547ad0910f2d8e6a390682c8fdfbc586b`
- **Scope:** documentation only. No product code, test, version number, release package, or Git tag was changed.
- **M6:** OPEN. **M7:** ON HOLD. **No public release.**

This page records what is *verified* about the recovery repository, so that earlier reports are not silently treated as facts. Where an earlier claim is preserved, it is labelled as a historical claim.

---

## 1. Terminology — read this first

| Term | Meaning here |
| --- | --- |
| **Snapshot** | A single Git commit containing the recovered file tree. Has no parent history. This is what `6b189b9` is. |
| **Checkpoint** | A commit *and* tag in a repository that carries full history, with a checksum manifest for its release artifacts. **None exists in this repository.** |
| **Release artifact** | A built `.deb`, source ZIP, or screenshot ZIP plus `SHA256SUMS`. **None is present in this repository.** |

Earlier documents use "checkpoint" loosely for `v0.6.8`–`v0.6.11`. In this repository only a **snapshot** exists. That distinction matters because a snapshot cannot be rolled back to, and cannot prove what changed between versions.

## 2. Verified state of this repository

| Property | Value |
| --- | --- |
| HEAD | `6b189b9547ad0910f2d8e6a390682c8fdfbc586b` |
| Commits | 1 (root, no parent) |
| Tags | 0 |
| Tracked files | 194 (8.1 MB total) |
| Working tree | clean at time of recording |
| Version string | `0.6.11` in `pyproject.toml`, `src/intentshell/__init__.py`, `desktop/qt_app.py` |
| Core artwork | 20/20 PNGs present; all 20 SHA-256 hashes match `desktop/assets/manifest.json` |
| Bespoke companion state art | 0/60 (declared honestly in the manifest) |

## 3. Artifacts that are missing

- Original Git history and the tags `v0.6.8`, `v0.6.9`, `v0.6.10`.
- Any `v0.6.11` commit or tag — including the unverified `33a4098`.
- `dist/` entirely: `softshell_0.6.11_all.deb`, transitional `intentshell_0.6.11_all.deb`, the source ZIP, the screenshot ZIP, and `SHA256SUMS.v0.6.11`.
- The `SHA256SUMS.v0.6.8` / `.v0.6.9` / `.v0.6.10` manifests referenced by the checkpoint documents.

The packaging pipeline itself is intact: `packaging/build-deb.sh 0.6.11 all` builds a 6.4 MB `.deb` containing all 20 artwork PNGs and no tests. Artifacts can be rebuilt, but a rebuild is **not** the same bytes as the originally published ones and cannot be verified against the original manifest.

## 4. The "1,431 missing files" report

A prior session reported **1,431 unsaved files**. **That number does not establish that 1,431 product files are missing.**

- No per-path manifest was captured alongside the count, so the report is unverifiable.
- For scale: the entire tracked tree here is **194 files / 8.1 MB**. A 1,431-file delta against that tree is larger than the tree.
- The count most likely describes **transient environment state** — for example a virtualenv (`.venv` alone contributes thousands of paths), caches, or build output — rather than product source.

**Until an archive is inspected and a per-path diff is produced, treat the figure as an unverified environment artifact, not as a recovery gap.** The recovery gap that *is* verified is the missing Git history described in §3.

## 5. Test status and its boundary

Measured on this snapshot with Python 3.11.2 and offscreen Qt 6.12.0: **281 collected, 276 passed, 3 failed, 2 skipped**. Phase 2 reports **58/58 without Zsh** and **59/59 with Zsh**.

The 3 remaining failures are one genuine recovery-integrity failure (the missing checkpoint tags) and two host-Python-sensitive rescue fixtures that pass on a host without Python 3.11. Full classification, including the Phase 2 check-registration behaviour and the list of simulated dependencies, is in [Test-count scope](TRACKER.md#test-count-scope-measured-2026-11-21).

**Boundary:** these runs used synthetic `tkinter`, GL, EGL, xkbcommon, and D-Bus shims on a headless container. They establish deterministic logic and regression status. They are **not** product validation and they close **no** M6 acceptance gate.

## 6. What closing M6 still requires

1. Restore the original Git history (or explicitly accept that this repository is snapshot-only).
2. Recover and hash-verify the four `v0.6.11` release artifacts.
3. Founder-host acceptance on Ubuntu 26.10 / Wave Terminal — hooks, visuals, companion states, and a live local-model round trip.

None of these can be completed from a container. See `M6_CHECKPOINT_v0.6.11.md` for commands, and record evidence per gate rather than a summary pass.
