# P6-S08 — Hosted diagnosis path on the public deployment

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 8 |
| Task ID | P6-S08 |
| Primary owner | Taha Ahmed (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Muhammad Rafique |
| Priority | High |
| Effort | 2 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
Let a visitor to the public link run the AI part of the core flow (incident → evidence → retrieval → diagnosis) on a bundled lab case, so the deployed product is more than a read-only replay. Repair and sandbox verification stay local and are shown from recorded runs. Rubric: B1/B2 (core features end to end in the deployed product), C5 (model inference endpoints), B4 (fallbacks).

## C. Prerequisites
- P6-S02 public host live (showcase mode).
- A free hosted model key (Groq or Mistral free tier) held only in the host's secret store. Creating the provider account is a human step.

## D. Technical background
- Showcase mode returns 403 for all non-GET requests, so the core flow cannot run publicly today.
- Evidence for bundled cases is pre-collected (no Docker on the host); retrieval runs on the host (deterministic, CPU); diagnosis calls the hosted model through the existing gateway.
- Abuse limits: allowlist of bundled case ids only, per-IP and global rate limits, daily call cap, timeout, max tokens.
- Fallback: on provider error, timeout or cap, return the recorded diagnosis for that case, clearly labelled "replayed", and log the fallback (P6-S09).

## E. Implementation instructions
1. Add one allowed write route in showcase mode: `POST /api/showcase/diagnose/{case_id}`; every other write stays 403.
2. Bundle pre-collected evidence and code snapshots for 5 to 10 test cases covering all four outcome classes.
3. Wire gateway with a hosted model; settings from env only; rate limiter and daily cap.
4. Replay fallback with a visible label in the UI.
5. UI: on the public site, a "Run diagnosis" button on bundled cases, showing retrieval context, diagnosis, latency, and whether it was live or replayed.
6. Update ADR 0002 with the endpoint, limits and secret handling.

## F. Checklist
- [ ] Single allowed write route, others still 403
- [ ] Bundled cases (all four classes)
- [ ] Hosted model via gateway, key in host secrets only
- [ ] Rate limits and daily cap
- [ ] Replay fallback, labelled
- [ ] UI button and result view
- [ ] ADR 0002 updated

## G. Expected deliverables
Modified: showcase middleware, gateway settings, frontend case view, ADR 0002. New: bundled case data, tests.

## H. Testing and validation
- Tests: allowlist enforced, non-allowlisted id 404/403, other writes 403, rate limit triggers, provider failure → replay with label.
- Live check on the public URL: one live diagnosis and one forced fallback.
- `git log -p` and repo scan show no key.

## I. Dependencies and integration
- **Depends on:** P6-S02, P1-S05 gateway.
- **Feeds:** P6-S09 (logged calls), P6-S15 (demo).

## J. Definition of done
Public link runs a live diagnosis with fallback; secrets only in host; owner approved.
