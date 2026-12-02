# P6-S09 — AI observability, performance and cost

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 9 |
| Task ID | P6-S09 |
| Primary owner | Muhammad Rafique (implementation); Claude (measurement on the deployed system) (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Taha Ahmed |
| Priority | High |
| Effort | 1.5 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
Log every model and tool call with model, prompt version, latency, tokens, cost, error and fallback, and report p50/p95 latency, cost per request and failure/fallback rate for the deployed system. Rubric: C6 (2), D7 (2).

## C. Prerequisites
- P1-S05 gateway, P1-S06 agent.

## D. Technical background
- JSONL log (one line per call) written by the gateway, not by callers, so nothing is missed. No extra Langfuse/MLflow containers (RAM on 6 GB laptops and free host).
- Prompt version = a hash of the rendered template file plus a human label in the template header.
- Cost: free tiers are USD 0 per call; also record the provider's published list price per token for the same model (official pricing page, date of check) so "cost if paid" is shown. Prices without a source are not stated.
- Fields: ts, run_id, case_id, component (retrieval/diagnosis/repair/tool), tool name, provider, model id, prompt label + hash, latency_ms, tokens in/out, status, error type, fallback used, cache hit.

## E. Implementation instructions
1. Gateway hook writes `logs/model_calls.jsonl` (path from settings); tool calls logged by the agent's tool dispatcher in the same schema.
2. Prompt label + hash in every template.
3. `GET /api/metrics/ai`: p50, p95, failure rate, fallback rate, calls, tokens, cost per request; per component and per model.
4. Results page panel showing the same numbers.
5. `task eval:perf` produces the D7 table from logs (local runs and the public host's logs).
6. Log retention and no secrets or full evidence text in logs.

## F. Checklist
- [ ] Gateway JSONL logging
- [ ] Tool-call logging
- [ ] Prompt label + hash
- [ ] Metrics endpoint
- [ ] UI panel
- [ ] D7 table script
- [ ] No secrets in logs (test)

## G. Expected deliverables
Modified: gateway, agent dispatcher, prompts, results page. New: metrics route, `task eval:perf`, tests.

## H. Testing and validation
- Unit tests with a fake gateway: success, error, timeout, fallback each produce a correct line.
- Percentile computation tested on known data.
- Secret-scan test on a log produced with a test key.

## I. Dependencies and integration
- **Depends on:** P1-S05.
- **Feeds:** P6-S04 (paper, AI card), P6-S10, P6-S15.

## J. Definition of done
Every call logged; D7 table produced from real logs; owner approved.
