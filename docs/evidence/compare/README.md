# Comparative evidence, 29 Nov 2026

polydb 0.2.0 (engine at commit `936ab44`) against PostgreSQL 16.15 alone and against PostgreSQL 16.15 + Redis 7.0.15, on one 2-vCPU Xeon VM (Ubuntu 24.04.5, ext4). Exact versions are in [`environment.txt`](environment.txt). Scripts are in [`bench/compare/`](../../../bench/compare/).

## Files

| File | Produced by | Content |
|---|---|---|
| `raw.jsonl` | `run_compare.sh` | one record per (system, size, workload, clients, repetition): median, p25, p75, p95, throughput, retries; plus load times |
| `summary.csv` | `run_compare.sh` | median over the 5 repetitions, with lowest and highest repetition median |
| `agreement.json` | `run_compare.sh` | the W3 report answer from every system at every size, and whether they agree (they do) |
| `meta.json`, `environment.txt`, `run.log` | `run_compare.sh` | arguments, seed (699), client library versions, machine |
| `crash-*.jsonl`, `crash-summary.jsonl`, `crash.log` | `run_crash.sh` | one record per crash trial; per system and mode, trials that left a half-written order and acknowledged orders lost |
| `join-scaling.jsonl` | `join_scaling.py` | the W3 report on the binary before (`3b2b921`) and after (`936ab44`) the expression hash join |
| `fsync-probe.json` | `fsync_probe.py` | raw fdatasync latency of the disk used (median 0.18 ms) |
| `footprint.json` | `footprint.sh` | resident memory and disk size of each system holding 100,000 customers and 200,000 orders |
| `figures/*.png` | `charts.py` | the four charts used in the final report |

## Headline results

| Question | Result |
|---|---|
| Is the three-model order write atomic under a crash? | polydb: 0 of 60 kill trials left a half-written order. PostgreSQL alone: 0 of 60. PostgreSQL + Redis: 12 of 30 application kills and 24 of 30 Redis kills did. No system lost an acknowledged order. |
| Atomic write latency, 1 client, 100,000 customers | polydb 0.45 ms, PostgreSQL 0.55 ms, PostgreSQL + Redis 0.71 ms (medians) |
| Point reads (one per model), 1 client | polydb 0.16 ms, PostgreSQL 0.30 ms, PostgreSQL + Redis 0.29 ms |
| Cross-model report at 100,000 customers | PostgreSQL 166 ms, PostgreSQL + Redis 619 ms, polydb 1,067 ms |
| What fsync costs polydb | durable 0.45 ms vs `--memory` 0.23 ms per order on this disk |

The write results depend on the disk's flush latency (0.18 ms here); see the final report for what transfers to other machines and what does not.
