# Week 13 rehearsal and final package checklist

Operational readiness review of the final package before submission, run on 2026-11-29 against `main` at commit `a9d8d09`, with fixes on branch `week13-rehearsal`. It records what was checked, what broke, what was fixed, and what to do if the live demo fails on the day.

**Two kinds of rehearsal are recorded here.** The *technical dry run* (every demo command, timed, on a clean copy) has been done and its results are below. The *spoken rehearsal* (Jai presenting aloud, timed, in conditions close to the final setting) can only be done by Jai; section 2 has the log to fill in for it.

## 1. Readiness at a glance

| Area | Status |
|---|---|
| Build, 212 Rust tests, smoke test, 45 driver checks on a fresh copy | pass (`docs/evidence/clean-run-2026-11-29.log`) |
| Every live-demo command in the run sheet | pass, timed below |
| CI on GitHub | green, last 8 runs |
| Links and file references in all Markdown | all resolve after fixes |
| Docker image | build defect found and fixed; image not built end to end (Docker Hub blocked here). **Do not demo with Docker** |
| Report, slide deck, submission forms | **not in the repository**; confirm they exist (section 5) |
| Narrative: artifact versus approved proposal | **open risk**; see risk 1 in section 4 |
| Spoken, timed rehearsal | **to do by Jai**; section 2 |

## 2. Rehearsal confirmation

### 2.1 Technical dry run (done)

Machine: Ubuntu 24.04.5, x86-64, 2 cores, 7.8 GB, Rust 1.97.0, Python 3.13.18. A presentation laptop will usually be faster.

| Demo step | Command | Result | Measured time |
|---|---|---|---|
| Prerequisites | `bash scripts/check_env.sh` | versions printed, nothing missing | under 1 s |
| Build from clean | `cargo build --release --locked` | ok, no warnings | 25 s |
| All tests | `cargo test --release --locked` | 212 passed, 13 targets | 50 to 56 s, mostly compiling |
| Smoke test | `bash scripts/smoke.sh` | `SMOKE OK ... (64 lines)` | 0.1 s |
| Shell: three models, cross-model rollback | see run sheet | output as expected | instant |
| DEFECT-01 guard | 34-parenthesis `SELECT` | `expression is nested deeper than 32 levels` | instant |
| Cross-model join and `EXPLAIN` | `SELECT u.name, e.user FROM users u JOIN DOCUMENT(events) e ON e.user = u.id` | 1 row; plan shows primary-key lookup | instant |
| Server | `bash scripts/serve.sh` | four listeners up | under 2 s |
| Redis write, PostgreSQL read | `redis-cli -p 6380 SET hello world`, `psql -h 127.0.0.1 -p 5433 -c "GET hello"` | `world` | under 0.1 s |
| Durability | stop server, start again, `redis-cli -p 6380 GET hello` | `world` | 3 s |
| Driver check | `bash scripts/driver_checks.sh` | `all driver checks passed` (45) | 5 s with a warm pip cache; allow 30 s or more on first run |
| Planner demo | `cargo run --release --locked -q --example explain_demo` | `EXPLAIN` / `EXPLAIN ANALYZE` plans | 0.2 s after build |
| Full reproducibility pass | `bash scripts/clean_run.sh` | `RESULT: CLEAN RUN PASSED` | about 2 min. Too long to run live |

**Timing lesson.** `cargo build` plus `cargo test` from clean costs about 80 seconds of dead air. Build and test *before* the session and show the test run in a second terminal that has already finished, or run `cargo test` while talking through the architecture slide.

### 2.2 Spoken rehearsal log (Jai to complete)

Do at least two full runs: one alone with a timer, one with a listener or recorded on the meeting platform that will be used. Use the presentation machine, the real slides, and the projector or screen share.

| Run | Date | Setting (room / platform, machine) | Target length | Actual length | Segments that overran | Demo problems | Questions that went badly | Fix applied |
|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | |
| 2 | | | | | | | | |

Confirmation: I rehearsed the full presentation and demo under conditions close to the final setting on the dates above.
Signed: ____________________

## 3. Run sheet for the final presentation

The final slot length is not stated in the assignment. This sheet assumes **15 minutes plus questions**. Scale the talk blocks, not the demo, if the slot is shorter.

Before the session: build and test in the repository; `rm -rf polydb-data`; check ports 7878, 6380, 5433 and 27018 are free (`ss -ltn`); open two terminals with a large font; open the README, `docs/evidence/planner-bench-2026-11-22.txt` and the backup slides in tabs.

| Time | Block | Show | Fallback if it fails |
|---|---|---|---|
| 0:00 | Problem and claim | title, one-sentence problem, what was built | none needed |
| 1:30 | Proposal to artifact | how the work moved from the HS1/HS2 GraphQL federation design to polydb, and why | have the answer to risk 1 written out |
| 3:00 | Architecture | one diagram: PBSQL front end, shared planner, three engines, one WAL-backed store, four protocols | none needed |
| 5:00 | Live demo 1: shell | three models, transaction across two models rolled back, cross-model join, `EXPLAIN` | `tests/fixtures/smoke.expected` and the backup screenshot slide |
| 7:00 | Live demo 2: protocols and durability | `serve.sh`; Redis write read through `psql`; restart; value still there | driver-check output in `docs/evidence/clean-run-2026-11-29.log`, step 5 |
| 8:30 | Evidence | 212 tests, 45 driver checks, CI, clean-run log, planner benchmark table | all are files; no live dependency |
| 10:30 | Hardening and defects | DEFECT-01 demo line; Dockerfile defect found in rehearsal | `docs/REPRODUCIBILITY.md` |
| 12:00 | Limits and honesty | in-memory working set, no auth, Docker unverified, AI-written share of the code | none needed |
| 13:30 | Value and close | what someone could use this for, what is next | none needed |
| 15:00 | Questions | section 4 | |

Demo commands, in order:

```sh
./target/release/polydb --memory
CREATE TABLE users (id INT PRIMARY KEY, name TEXT NOT NULL)
INSERT INTO users VALUES (1, 'Ada')
db.events.insert({_id: 1, user: 1})
SET last_user 1
BEGIN
DELETE FROM users
DEL last_user
ROLLBACK
SELECT * FROM users
GET last_user
SELECT u.name, e.user FROM users u JOIN DOCUMENT(events) e ON e.user = u.id
EXPLAIN SELECT * FROM users WHERE id = 1
.exit

bash scripts/serve.sh                                  # terminal 1
redis-cli -p 6380 SET hello world                      # terminal 2
psql -h 127.0.0.1 -p 5433 -c "GET hello"
# Ctrl+C in terminal 1, start serve.sh again, then:
redis-cli -p 6380 GET hello
```

Keep this file open so the commands can be pasted if typing goes wrong. Pasting is acceptable in a live presentation; the walkthrough rule against pasting applied to the recorded Hard Stop 5 video.

## 4. Likely questions and prepared answers

### Risk 1: the artifact differs from the approved proposal

*Supervisor prompt: what one question would most expose a weak point in the narrative?* This one: **"Your HS1 and HS2 packages commit to a Python GraphQL federation layer with `@store` directives, a PostgreSQL/MongoDB oracle and a crossover benchmark. Why is the final artifact a Rust multi-model database?"**

Nothing in the repository explains the change. `docs/AUDIT.md` (A-16) and `docs/REPRODUCIBILITY.md` (F-12) only note that course documents say "polystore" and the files say "polydb". Before the presentation Jai needs a short, true answer covering: when the topic changed, why, whether the supervisor approved it, and which HS1 objectives carried over (for example, the data-movement and pushdown questions map onto PBSQL pushdown in `docs/PBSQL.md`; the correctness oracle maps onto `tests/differential.rs`). Put it on slide 2 rather than waiting to be asked.

### Other likely questions

| Question | Answer from the evidence |
|---|---|
| Why build an engine instead of using PostgreSQL with JSONB? | The point is one transactional store under three data models and their native protocols; a single commit can change a table, a document and a key atomically, and unmodified Redis, PostgreSQL and MongoDB drivers connect. It is a research prototype, not a replacement. |
| What survives a crash? | Every acknowledged commit is fsynced to the write-ahead log before it is acknowledged. Tested by killing the server (`tests/persistence.rs`), a fail-point crash storm (`tests/wal_recovery.rs`) and torn-log tests. Power loss is not testable here (O-7). |
| How do you know results are correct? | 212 Rust tests; a randomised differential test against a reference model; 45 checks through third-party drivers; CI on every push. |
| Who wrote the code? | Be direct: most of the post-Hard-Stop-5 engine was AI-written and is disclosed in `docs/AI_USAGE_LOG.md`. Then show you understand one subsystem in depth. |
| What does not work? | No authentication or TLS; working set must fit in RAM; Redis and PostgreSQL listeners pre-allocate large declared messages (open); Docker image unverified; only Linux tested. README "Known limits". |
| How fast is it? | Planner benchmark, 100,000 rows: primary-key lookup 0.01 ms against 69 ms unindexed; the planner correctly falls back to a sequential scan at 60% selectivity. Numbers are from a 4-CPU Xeon, release build, in memory. |
| What did the rehearsal find? | The Dockerfile could not build (missing `benches/`), and the docs had drifted (test counts, line counts, a nonexistent test file, "CI never ran"). All fixed; section 6. |
| If the live demo fails, can the evidence carry the project? | Yes: every claim in the evidence block is a file in the repository or a CI run, none needs the network or a live server. |

## 5. Package completeness audit

| Element | Location | Status |
|---|---|---|
| Source code | `src/` (about 19,300 lines, no third-party crates) | present, builds clean |
| Tests | `tests/`, `src/*/tests.rs` | present, 212 pass |
| Driver check | `tests/drivers.py`, `tests/requirements-drivers.txt` | present, 45 pass |
| README with quick start, expected output, troubleshooting | `README.md` | present; counts corrected |
| Runbook, environment, data, storage, indexing, PBSQL, reference | `docs/` | present |
| Reproducibility record and logs | `docs/REPRODUCIBILITY.md`, `docs/evidence/` | present; Week 13 run added |
| Evidence index and checksum manifest | `docs/EVIDENCE.md`, `docs/evidence/MANIFEST.sha256` | rewritten and regenerated |
| Benchmark snapshots (fallback evidence) | `docs/evidence/*bench*.txt` | present |
| Walkthrough script | `docs/WALKTHROUGH.md` | present; numbers corrected |
| Rehearsal record, contingency plan | this file | new |
| AI usage log | `docs/AI_USAGE_LOG.md` | new; **verification column for Jai** |
| License | `LICENSE` (MIT, Jai Behl) | present |
| Container, task runner, CI | `Dockerfile`, `Makefile`, `.github/workflows/ci.yml` | present; Dockerfile fixed |
| Course packages HS1, HS2 | `CISC699_HardStop1_*.docx`, `CISC699_HardStop2_*.docx` | present |
| Packages for later hard stops (HS3, HS4) | not in repository | **confirm** submitted elsewhere, or add for completeness |
| Final report | not in repository | **missing here: confirm it exists and add it or link it** |
| Slide deck, including architecture slide and backup screenshot slide | not in repository | **missing here: confirm** |
| Recorded Hard Stop 5 walkthrough video | not in repository | **confirm** link works |
| Course submission forms | course site | **confirm** |

## 6. Issues found and fixed

| # | Issue | Severity | Fix |
|---|---|---|---|
| R-01 | `Dockerfile` copied `src/` and `tests/` but not `benches/`; `Cargo.toml` declares `[[bench]] perf`, so `cargo build` failed at manifest parsing. Any `docker build` or `make docker` would fail. | high (broken artifact path) | copy `benches/` and `examples/`; replayed build, test and smoke steps on the copied files: pass |
| R-02 | README said the library has 31 tests (6 + 25); it has 34 (23 PBSQL, 6 SQL, 3 storage, 2 codec). Expected-output block omitted 4 test targets. | medium (a reviewer comparing output would see a mismatch) | corrected; all 13 targets listed, total 212 stated |
| R-03 | README test table: PBSQL front end 25 (actual 23), "37 + 6", no row for `tests/document_storage.rs`. | medium | corrected |
| R-04 | README said the engine is about 11,400 lines; walkthrough said 5,600. Actual: about 19,300. | medium | corrected in both |
| R-05 | README "Known limits" said there is no lock file; the engine creates and holds a `LOCK` file and `tests/persistence.rs` tests it. | medium (understates the work) | line removed |
| R-06 | README repository layout omitted four test files, `benches/`, `examples/`, `STORAGE.md`, `PBSQL.md` and the course packages. | low | added |
| R-07 | Makefile help said 31 unit tests and 39 driver checks. | low | 212 broken down; 45 |
| R-08 | Walkthrough script said 22 + 23 + 1 tests and that CI had never run. | medium (would be read aloud) | corrected |
| R-09 | `docs/STORAGE.md` cited `tests/recovery.rs`, which does not exist. | low (broken reference) | pointed at `tests/persistence.rs` |
| R-10 | `ci.yml`, `REPRODUCIBILITY.md` (O-2) said CI had never run; it has run green on every push since at least 2026-11-22. | medium (understates evidence) | O-2 closed; comment updated |
| R-11 | O-8 (LICENSE placeholder) still open; the holder was set on 2026-11-21. | low | closed |
| R-12 | `docs/EVIDENCE.md` said the package has no version history and embedded the 2026-11-11 manifest; `sha256sum -c` failed on 30 files and 2 missing files. | high (evidence check fails for a grader) | rewritten; manifest regenerated |
| R-13 | No AI usage log in the repository although 28 of 35 commits are AI-authored; course logs stop at 2026-09-27. | high (rubric item 5) | `docs/AI_USAGE_LOG.md` from git history; verification column left for Jai |
| R-14 | Proposal-to-artifact change not explained anywhere. | high (narrative) | **not fixable by editing files**; answer prepared as risk 1 for Jai to complete |

Checked and found correct: every relative Markdown link and anchor; version 0.2.0 in `Cargo.toml`, README, Dockerfile tag and Makefile; pinned driver versions; `config/polydb.env.example` (the `config/polydb.env` it mentions is a local copy, correctly git-ignored).

## 7. Contingency plan

Organised by the assignment's four tool dimensions.

| Dimension | Risk on the day | Prevention | Fallback |
|---|---|---|---|
| Machine | presentation machine lacks Rust, wrong adapter, small font, projector resolution | rehearse on the actual machine; `bash scripts/check_env.sh` the day before; build in advance; carry an adapter | second laptop with the repository built; failing that, present from the evidence files and screenshots |
| Architecture | audience cannot follow three models in one engine | one architecture slide; repository layout in README | backup screenshot slide of each demo step |
| Computational | build or tests take too long live; a port is taken; a demo command fails | prebuilt `target/`; `rm -rf polydb-data`; `ss -ltn` for the four ports; paste commands from section 3 | `tests/fixtures/smoke.expected` (exact expected session), `docs/evidence/clean-run-2026-11-29.log`, `docs/evidence/planner-bench-2026-11-22.txt`; optionally a screen recording of the demo made on the rehearsal day |
| API / live dependencies | polydb calls no external service, needs no key or account, and has no rate limits. The only network dependency is PyPI for the first driver-check run; the meeting platform is the other live dependency | run `driver_checks.sh` once beforehand so `.venv/` exists; test screen share on the platform | show the driver-check section of the clean-run log; for platform failure, share the slides as PDF and talk through the evidence |

Do not demo Docker or run `clean_run.sh` live: the first is unverified, the second takes about two minutes.

## 8. Formatting, naming and versioning checklist

| Check | Status |
|---|---|
| Artifact version 0.2.0 everywhere | yes |
| Name: "polydb" is the artifact, "polystore" the course project name (AUDIT A-16) | documented; say it once in the talk |
| Course file naming `CISC699_<Stage>_<Title>.docx` | followed by HS1 and HS2; use the same pattern for the final report |
| Final artifact pinned to a commit | merge `week13-rehearsal` into `main`, then tag it (for example `v0.2.0-final`) and, if the course wants a download, create a GitHub release with a source zip |
| Checksum manifest matches the submitted copy | regenerate with the command in `docs/EVIDENCE.md` if anything changes after this rehearsal |

## 9. Open items only Jai can close

1. Do the spoken, timed rehearsal and fill in section 2.2.
2. Write the answer to risk 1 and put it on a slide.
3. Confirm the final report, slide deck, and HS3/HS4 packages exist; add or link them.
4. Complete the verification column in `docs/AI_USAGE_LOG.md` and sign it; confirm row 8.
5. Review and merge branch `week13-rehearsal`, then tag the final commit.
6. Optional: build the Docker image once on a machine with Docker Hub access to close O-1.
