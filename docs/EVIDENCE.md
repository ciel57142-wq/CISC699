# Evidence index

This file indexes the evidence and records exactly which files the final clean run covered. `MANIFEST.sha256` lists the SHA-256 checksum of every tracked file (except itself and this index) at the final-evidence commit. To check a copy or the submitted zip, run from the repository root:

```sh
sha256sum -c docs/evidence/MANIFEST.sha256
```

Every line should end in `OK`. The manifest covers every tracked file except itself and this repository's `.git/` directory. It was regenerated for the Week 13 final package (2026-11-29); the Hard Stop 5 manifest of 2026-11-11 is in commit `bba0263`.

## Evidence assets

| Asset | Location | What it shows |
|---|---|---|
| Clean-run log (final) | [`evidence/clean-run-2026-11-29.log`](evidence/clean-run-2026-11-29.log) | fresh copy: build, 214 tests in release and debug builds, smoke comparison, 45 driver checks; ends with `RESULT: CLEAN RUN PASSED` |
| Clean-run log (Hard Stop 5) | [`evidence/clean-run-2026-11-11.log`](evidence/clean-run-2026-11-11.log) | the earlier pass, kept for comparison |
| Comparative and crash evidence | [`evidence/compare/`](evidence/compare/README.md) | polydb vs PostgreSQL 16 vs PostgreSQL 16 + Redis 7: latency, crash consistency, footprint, before/after DEFECT-03 |
| Planner and document benchmarks | [`evidence/planner-bench-2026-11-22.txt`](evidence/planner-bench-2026-11-22.txt), [`evidence/doc-bench-baseline-2026-11-22.txt`](evidence/doc-bench-baseline-2026-11-22.txt) | index and planner measurements from 22 Nov |
| Diagrams | [`diagrams/`](diagrams/) | architecture and commit/recovery flow (Graphviz sources and PNGs) |
| Checksum manifest | [`evidence/MANIFEST.sha256`](evidence/MANIFEST.sha256) | SHA-256 of every tracked file at the final-evidence commit |
| Golden output | [`../tests/fixtures/smoke.expected`](../tests/fixtures/smoke.expected) | the exact output the smoke script must produce |
| Smoke input | [`../tests/fixtures/smoke.commands`](../tests/fixtures/smoke.commands) | the scripted session |
| Hardening tests | [`../tests/hardening.rs`](../tests/hardening.rs) | 24 failure-path tests: 5 regression tests for DEFECT-01, 1 for DEFECT-02 |
| Audit record | [`AUDIT.md`](AUDIT.md) | what was found in the received package and what was changed |
| Reproducibility record | [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) | method, result, friction points, open items |
| Rehearsal record | [`REHEARSAL.md`](REHEARSAL.md) | Week 13 rehearsal (29 Nov, before the final-evidence changes), package checklist, issues fixed, contingency plan |
| AI usage log | [`AI_USAGE_LOG.md`](AI_USAGE_LOG.md) | what AI assistance produced and how it was checked |
| CI history | GitHub Actions, workflow `ci` | every push builds, tests and smoke-tests; the `docker` job builds the image |

## Files changed and unchanged from the received package

Verified byte-for-byte against the uploaded `polydb.zip`: `Cargo.toml`, `Cargo.lock`, `tests/integration.rs`, `tests/drivers.py`, and nine of the thirteen files under `src/`. The other four (`value.rs`, `sql.rs`, `doc.rs`, `mongo.rs`) carry the DEFECT-01 fix: 145 lines added and 11 changed. `README.md` was rewritten; its command reference moved to `docs/REFERENCE.md`. Every other file is new.

## Manifest

Regenerate after any change with:

```sh
git ls-files | grep -v -e '^docs/evidence/MANIFEST.sha256$' -e '^docs/EVIDENCE.md$' | sort | xargs sha256sum > docs/evidence/MANIFEST.sha256
```
