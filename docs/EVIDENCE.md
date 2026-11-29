# Evidence index

Where each piece of evidence for the final package lives, and how to check that a copy of the repository is the one that was verified.

The repository is versioned on GitHub (`github.com/ciel57142-wq/CISC699`), so the commit id is the primary record of what was verified. The checksum manifest is for copies that leave version control, such as a zip uploaded to the course site. To check a copy, run from the repository root:

```sh
sha256sum -c docs/evidence/MANIFEST.sha256
```

Every line should end in `OK`. The manifest covers every tracked file except itself and this repository's `.git/` directory. It was regenerated for the Week 13 final package (2026-11-29); the Hard Stop 5 manifest of 2026-11-11 is in commit `bba0263`.

## Evidence assets

| Asset | Location | What it shows |
|---|---|---|
| Week 13 clean-run log | [`evidence/clean-run-2026-11-29.log`](evidence/clean-run-2026-11-29.log) | the final-package reproducibility pass: build, 212 Rust tests, smoke, 45 driver checks, unoptimised tests; ends with `RESULT: CLEAN RUN PASSED` |
| Hard Stop 5 clean-run log | [`evidence/clean-run-2026-11-11.log`](evidence/clean-run-2026-11-11.log) | the original pass, before the SQL, storage, document and PBSQL expansions |
| Planner benchmark | [`evidence/planner-bench-2026-11-22.txt`](evidence/planner-bench-2026-11-22.txt) | 100,000-row indexed versus unindexed timings and estimated versus actual rows; the backup if a live benchmark cannot run |
| Document benchmark baseline | [`evidence/doc-bench-baseline-2026-11-22.txt`](evidence/doc-bench-baseline-2026-11-22.txt) | document-model timings before and after the storage optimisations |
| Checksum manifest | [`evidence/MANIFEST.sha256`](evidence/MANIFEST.sha256) | SHA-256 of every file in the final package |
| Golden output | [`../tests/fixtures/smoke.expected`](../tests/fixtures/smoke.expected) | the exact output the smoke script must produce |
| Smoke input | [`../tests/fixtures/smoke.commands`](../tests/fixtures/smoke.commands) | the scripted session |
| Hardening tests | [`../tests/hardening.rs`](../tests/hardening.rs) | 23 failure-path tests, 5 of them regression tests for DEFECT-01 |
| CI history | GitHub Actions, workflow `ci` | every push builds, tests, smoke-tests and runs the driver check |
| Audit record | [`AUDIT.md`](AUDIT.md) | what was found in the package received at Hard Stop 5 and what was changed |
| Reproducibility record | [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) | method, results of both passes, friction points, defects, open items |
| Rehearsal record | [`REHEARSAL.md`](REHEARSAL.md) | Week 13 rehearsal, package checklist, issues fixed, contingency plan |
| AI usage log | [`AI_USAGE_LOG.md`](AI_USAGE_LOG.md) | what AI assistance produced and how it was checked |
