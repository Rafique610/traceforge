# P6-S07 — Reproduce the main results table (live re-run metric)

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 7 |
| Task ID | P6-S07 |
| Primary owner | Muhammad Rafique |
| Supporting | Claude (runs the regeneration from a clean clone); Ruhan approves (reassigned 2 Dec 2026, ADR 0004 §7) |
| Priority | Highest (A4 gate) |
| Effort | 1.5 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
One command that regenerates the paper's main results tables from frozen inputs, and one deterministic metric the evaluator can re-run live in under 2 minutes with no network and no LLM. Rubric: D (re-run a metric on request), E5 (script regenerates the main results table), deduction for unverifiable results.

## C. Prerequisites
- P6-S05 (which tables, which runs), P5-S06 retrieval benchmark.

## D. Technical background
- **Live part:** retrieval Recall@5, MRR, nDCG@10 for R0 (ripgrep), trace-only, L (BM25) and G (graph) on the frozen test split. Deterministic; prints the manifest sha256 so the evaluator sees the frozen split was used.
- **Replay part:** LLM tables (diagnosis, repair, 2x2, model comparison) are recomputed from saved, hashed run records, not by calling a model. Each record's hash is checked first.

## E. Implementation instructions
1. `scripts/reproduce.py` (or `task reproduce`) with two modes: `--live-retrieval` and `--all`.
2. `--live-retrieval`: verify `datasets/manifests/test.sha256`, run retrieval for all arms, print the table, compare to the committed expected table, exit non-zero on mismatch.
3. `--all`: verify run-record hashes, recompute every table in `docs/research/a4-claims.md` via the P3-S02 metrics and P5-S02 statistics, write `results/a4/tables/*.md` and `*.csv`.
4. Record environment (Python version, package lock hash, git SHA) in the output.
5. `REPRODUCE.md` at repo root: requirements, data access, the two commands, expected runtime.
6. Add `--live-retrieval` to CI.

## F. Checklist
- [ ] Live retrieval mode, < 2 min, offline
- [ ] sha256 check of manifest
- [ ] Replay mode recomputes all claimed tables
- [ ] Run-record hash check
- [ ] Expected-output comparison
- [ ] `REPRODUCE.md`
- [ ] In CI

## G. Expected deliverables
New: `scripts/reproduce.py`, `REPRODUCE.md`, `results/a4/tables/`, CI job.

## H. Testing and validation
- Fresh clone on the other member's laptop: both modes reproduce the committed tables exactly.
- Timed run of `--live-retrieval` with network disabled.
- Tampering one run record makes `--all` fail with a clear message.

## I. Dependencies and integration
- **Depends on:** P6-S05, P5-S06, P5-S02.
- **Feeds:** P6-S04 (paper tables), P6-S15 (demo), submission reproducibility package.

## J. Definition of done
Both modes pass on both laptops and in CI; owner approved.
