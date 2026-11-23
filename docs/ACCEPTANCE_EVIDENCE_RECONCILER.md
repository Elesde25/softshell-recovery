# Offline M6 Evidence Intake & Reconciler

`python -m intentshell.acceptance_reconcile` reads the existing native acceptance harness JSON, SHA-256 manifests and optional requirement-specific sidecars. It is standard-library-only and runs offline. It does not run probes, import GUI modules, execute attachments, install packages, mutate source reports, read environment variables, or change application state. It emits Markdown to stdout and JSON to stderr. With `--out-dir`, it writes content-addressed summaries using exclusive creation; it will not replace different historical content.

## Collection on the native host

The portable collector is `scripts/collect-m6-evidence.sh`. Copy it and the reconciler/docs from the source handoff to the target without requiring Arena access. It must be invoked from a checkout containing the existing read-only harness if generating a fresh report:

```bash
scripts/collect-m6-evidence.sh --output ./m6-evidence-2026-11-21 \
  --attachment "$HOME/evidence/command-center.png" \
  --attachment "$HOME/evidence/gpu-comparison.txt"
```

This runs the existing harness only with `--skip-tests`, copies only explicitly selected regular non-symlink attachments, bundles the standalone reconciler and matrix/checklist, and generates `SHA256SUMS`. It never runs tests, installers, package managers, repairs or notifications. `--output` must name a new directory. Alternatively, use `--report existing-harness.json` to package a report already generated; no harness is run in that mode. The script does not discover user files or collect credentials. No claim is made that this collector has run on Ubuntu 26.10 unless the actual package evidence says so.

Verify the untouched collection:

```bash
cd ./m6-evidence-2026-11-21
sha256sum -c SHA256SUMS
```

Use a copied `evidence-template.json` to create `review.json`. Do not alter the captured report or original manifest. Store screenshot/diagnostic evidence under `attachments/`; sidecar references are relative to the sidecar directory and include file hashes. After all additions, create a new full-package manifest excluding both manifests:

```bash
find . -type f ! -name SHA256SUMS ! -name SHA256SUMS.review -print0 \
  | sort -z | xargs -0 -r sha256sum > SHA256SUMS.review
sha256sum -c SHA256SUMS.review
```

An evidence package may contain different reports from different sessions; preserve each and pass all report paths. Reconcile with explicit human review of the exact sidecar digest:

```bash
python3 acceptance_reconcile.py \
  --report acceptance.json --report prior-session/acceptance.json \
  --evidence review.json --manifest SHA256SUMS.review \
  --review-sidecar-sha256 "$(sha256sum review.json | cut -d ' ' -f1)" \
  --out-dir ./reconciliation
```

The `--review-sidecar-sha256` flag records that an operator deliberately reviewed that exact sidecar; it does not authenticate that person's identity or authority. Approval records are untrusted assertions with no cryptographic identity semantics. Authentication/authorization would require an externally configured trust root (for example, an independently managed signing-key allowlist, certificate/identity provider and role policy); this tool has no such configuration or enrollment flow, and never auto-enrolls reviewers. Sidecars without an intact package manifest remain unaccepted. Summaries include report/sidecar hashes, manifest verification, host identity as **reported**, `host_identity_independently_verified: false`, evidence source provenance, manual review **PENDING** or recorded-but-unauthenticated, and conflict/incompleteness status. File paths, command output and environment values are not copied into summaries.

## Sidecar schema (version 1)

```json
{
  "schema_version": 1,
  "evidence": [
    {
      "requirement_id": "M6-03",
      "status": "PASS",
      "observed_at": "2026-11-21T12:00:00+00:00",
      "environment": {"os": "ubuntu", "version": "26.10", "machine": "x86_64"},
      "kind": "visual_inspection",
      "references": [{"path": "attachments/command-center.png", "sha256": "<64 lowercase hex chars>"}]
    }
  ]
}
```

Paths must be relative, traversal-free, symlink-free, confined to the evidence root and match both the sidecar digest and a verified package manifest entry. JSON and manifests are capped at 10 MiB each; manifest inputs collectively are capped at 256 MiB; attachments are capped at 50 MiB each. Reads use bounded no-follow file descriptors and verify stable file metadata across reads. Manifest paths must be canonical NFC and case-fold collisions are rejected per evidence root. **ZIP/tar archives are not accepted or extracted**: inspect/extract packages only in a separately isolated, resource-limited environment, then provide explicit regular files. This intake has no archive-extraction or execution feature. Evidence timestamps require a timezone and must be current (365-day default; a different window requires policy justification). Unknown requirement IDs, malformed values, missing attachments and mismatched checksums are reported and cannot yield PASS.

M6-05 and M6-17 PASS additionally require `approval: {"decision":"approve","references":[...]}` and explicit CLI review. Approval references must also be manifest-listed and hash-valid. Signature/identity is **not** authenticated; manual authorization remains external.

M6-12 additionally requires `kind: physical_gpu`, `origin: native_hardware_observation`, normalized PCI BDF, model/provider/version/time, a comparison reference whose hash matches a validated attachment, and a fresh Ubuntu 26.10 harness report with nonzero AMD inventory. Automated/fixture evidence kinds cannot satisfy GPU acceptance. The reconciler explicitly reports `host_identity_independently_verified: false`; matching hashes establish content integrity, not that hardware, GUI activity, host identity, evidence source, or founder approval claims are true.

## Reconciliation policy and safety

- Harness dependency/command PASS never proves GUI/runtime behavior. It cannot replace visual inspection.
- Debian reports cannot satisfy Ubuntu-specific PASS. Missing evidence is NOT TESTED; reported prerequisite blockers remain BLOCKED; failed checks remain FAIL; same-time conflicting evidence remains NOT TESTED. Later sessions do not erase prior results.
- Duplicate sidecars/manifests and conflicting manifest hashes are diagnosed. Corrupt source files are left untouched.
- Manual approvals are never generated or inferred automatically. Explicit sidecar review is required for manual evidence to affect a row; signatures are not cryptographically verified.
- The tool does not determine evidence authenticity. An independent reviewer must assess provenance before M6 closure. M6 remains OPEN; M7 remains ON HOLD.

## Job 42 one-command source-to-package runner

On an authorized Ubuntu 26.10 workstation, use `scripts/m6-native-handoff.sh --source-archive <verified.zip> --source-sha256 <trusted-64-hex> --output <new-directory>`. The supplied outer digest must come from the approved handoff channel. The runner validates bounded ZIP paths/resources, every embedded manifest entry and matching extracted source files; runs only the existing Job 32 harness with `--skip-tests`; calls this existing reconciler for all 17 rows; and invokes the Job 38 collector. It never launches a GUI, executes imported evidence, installs software, mutates configuration, runs a test suite, repairs, or overwrites prior output. Missing dependencies remain BLOCKED in their relevant checks; all manual GUI/hardware/approval outcomes remain unverified. Full remote instructions: `docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md`; validation/limitations: `docs/JOB42_REPORT.md`.

## Job 40 native handoff status

No additional software feature is required by the Job 40 coverage audit. Before M6 can close, run the existing read-only preflight on the actual Ubuntu 26.10 target, then perform only the human checklist items relevant to all 17 requirements. Preserve requirement-specific evidence and report external provenance limitations. Do not run tests/setup/installers on the target unless individually reviewed; do not execute repairs, rollback, or test notifications. The current environment has no PySide6, tkinter, NumPy, Ubuntu target, or AMD GPU. See `docs/JOB40_REPORT.md` for the exact exclusions, counts, and native execution plan.
