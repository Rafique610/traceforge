# Assignment 4 plan: council verdict (30 Nov 2026)

Source of steps P6-S05 to P6-S15. Five independent advisors (contrarian, first principles, expansionist, outsider, executor) answered "how do we take TraceForge from the end of A3 to a complete, deployed, tested A4 submission?", then five anonymous peer reviews, then a synthesis. Inputs: `Assignment#4.pdf`, `Assignment_4_Evaluation_Rubric_Form.pdf`, `docs/domain/traceforge/index.md`, `TEAM_WORK_DISTRIBUTION.md`, ADR 0002.

## Agreed (high confidence)
- Marks pay for verifiable claims, not new features: evaluators re-run a metric live, unverifiable results can zero the written work (-10), the viva is 8 per member, D+E are 45 marks.
- The live re-run metric is deterministic retrieval (Recall@5, MRR, nDCG@10, BM25 vs graph) on the frozen test split, offline, under 2 minutes, printing the split sha256.
- Deploy in week 1; time-box the host choice (Render + Neon first, Koyeb fallback). Say plainly that lab and sandbox run locally.
- Code written by the Claude-assisted session and not reviewed by its owner is the largest viva risk. Each owner re-runs and signs off, or it is removed.
- Rubric C1 wants branches and pull requests for major changes; history cannot be fixed later.
- Observability as a JSONL log of every model call plus a metrics view; no extra Langfuse containers on 6 GB laptops.
- Cut: dense/hybrid retrieval, P5-S09, P5-S11, P5-S13, P5-S14, extra model-sensitivity runs, frontend polish.

## Resolved disagreements
- Evaluation volume: a full 2x2 x 3 replicates over the test split is ~1,700 sandboxed runs. Lock a finishable subset from measured seconds per case before starting (P6-S05).
- Phase 5: drop the extra studies, keep P5-S02 (statistics) and P5-S03 (factorial runs); they carry most of Stage E.
- Public deployment: read-only showcase alone cannot run the core incident-to-review flow publicly (non-GET returns 403). Add one rate-limited hosted diagnosis path with replay fallback (P6-S08).

## Blind spots found in peer review
1. Replicates at temperature 0 (and deterministic retrieval) give zero variance; seeds alone are meaningless. Variation must come from splits, case-level bootstrap or sampling at T>0 (P6-S05).
2. D1 needs >=100 held-out labelled examples per main AI component (domain doc says >=50; rubric says 100). The frozen test split has 151 cases (67 application_code, 60 configuration, 12 runtime_dependency, 12 insufficient_evidence).
3. A3 feedback and scope changes are worth 3 marks (P6-S13).
4. Related work must use real, re-verified references (P6-S04).
5. Human evaluation should use raters other than the authors (P6-S11).
6. Demo fallback: recorded video and replayed runs; warm the free host before the slot (P6-S15).
7. Missing tests: sandbox escape and resource limits (P6-S01), end-to-end through the real frontend, timeout and capped-output fallbacks (P6-S10), audit that no LLM does deterministic work (P6-S10).

## First action
P6-S05: write the frozen claims table.
