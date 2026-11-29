# AI usage log

Disclosure of generative-AI assistance in this repository, continuing the logs in the Hard Stop 1 package (§1) and the Hard Stop 2 package (§1), which end on 2026-09-27.

The rows below are taken from the repository's own history (`git log`), so they are a record of what was committed, not an estimate. Commits authored as `Claude <noreply@anthropic.com>` were written by Claude (Anthropic) working in this repository. Commits authored as `ciel57142-wq` or `Ciel` were made by Jai Behl.

## Summary from version control (to commit `a9d8d09`, 2026-11-23)

| Author | Commits | What they contain |
|---|---|---|
| Jai Behl (`ciel57142-wq`, `Ciel`) | 7 | course packages (HS1, HS2), the Hard Stop 5 package (`nov-11`), LICENSE holder, merges of pull requests #1 and #2 |
| Claude (Anthropic) | 28 | engine expansion after Hard Stop 5: storage and WAL, planner and indexes, PBSQL, document engine, protocols, most test suites, benchmarks, documentation updates, branch merges |

From the first commit to `a9d8d09` the repository grew by 30,791 lines across 92 files. Most of the code and tests added on 2026-11-21 to 2026-11-23 were AI-written.

## Itemized log

The "Student verification" column is for Jai Behl to complete. It should say what was actually checked, for example "read the diff", "re-ran the tests", "can explain this design in the defence", or "not reviewed in detail". An honest "not reviewed" is better than an overstated check.

| # | Date | Tool | Task | Nature of use | Commits / files | Student verification |
|---|---|---|---|---|---|---|
| 1–7 | 9/13–9/27 | Claude (Anthropic) | HS1 and HS2 packages | as recorded in HS1 §1.2 and HS2 §1 | `CISC699_HardStop1_*.docx`, `CISC699_HardStop2_*.docx` | as recorded there |
| 8 | 11/11 | to be confirmed by Jai | Hard Stop 5 reproducibility package: audit, scripts, docs, hardening tests, DEFECT-01 fix | committed by Jai; the style of `docs/` matches later AI-written material, so state here whether AI drafted it | `bba0263` (`docs/`, `scripts/`, `tests/hardening.rs`, `Dockerfile`, `Makefile`) | |
| 9 | 11/21 | Claude (Anthropic) | storage, planner, PBSQL front end, constraints, document aggregation, KV TTL, PostgreSQL extended protocol, property-based and relational tests | code generation, test generation, bug fixing (three bugs found by the property tests) | `d6b0f63` … `f6d5da2` (13 commits, PRs #1 and #2) | |
| 10 | 11/22 | Claude (Anthropic) | durable persistence, WAL and crash recovery, SQL expansion, query planner, document engine, document benchmark | code generation, test generation, performance measurement | `59d7b3d` … `abee4be` (9 commits) | |
| 11 | 11/23 | Claude (Anthropic) | document index diffing, PBSQL parser, merging four branches into `main` | code generation, merge conflict resolution | `28c134c` … `a9d8d09` (6 commits) | |
| 12 | 11/29 | Claude (Anthropic) | Week 13 rehearsal and final-package audit | ran the clean-run pass, tests, driver checks and every demo command; checked links, file references and counts; found and fixed the Dockerfile build defect and documentation drift; wrote `docs/REHEARSAL.md`, this log, and the refreshed evidence manifest | branch `week13-rehearsal` | |

## Critical review: what to be ready to defend

AI-written code is the student's responsibility once submitted. Before the final presentation, the points most likely to be questioned are:

1. **Ownership of the engine.** 28 of 35 commits are AI-authored. Be ready to explain, without notes, how a write reaches the write-ahead log and survives a crash (`src/storage.rs`, `docs/STORAGE.md`), how the planner chooses an index (`docs/INDEXING.md`), and how one PBSQL query reaches three engines (`docs/PBSQL.md`).
2. **Verification was by tests the same assistant wrote.** The independent checks are the randomised differential test against a reference model (`tests/differential.rs`), the 45 checks through unmodified third-party drivers, and the CI runs. Say so plainly.
3. **Measurements.** The benchmark files in `docs/evidence/` were produced by running code, not written by hand; they come from a 4-CPU Xeon and are not comparable to a laptop.
4. **The change of topic.** The HS1 and HS2 packages propose a Python GraphQL federation layer; the delivered artifact is a Rust multi-model engine. The reason for that change, and when it was approved, is the student's to state; see [REHEARSAL.md](REHEARSAL.md#risk-1-the-artifact-differs-from-the-approved-proposal).

## Academic integrity attestation

To be signed by the student after completing the verification column.

Signed: ____________________ Date: __________
