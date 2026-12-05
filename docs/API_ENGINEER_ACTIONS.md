# Engineer actions and live progress (API)

All under `/incidents/{id}`. Showcase mode (`TRACEFORGE_SHOWCASE_MODE`) keeps every non-GET request at 403.

## Guidance
- `POST /incidents/{id}/guidance` with body `{"kind": "hint"|"constraint"|"question"|"evidence"|"change_request", "text": "1..2000 chars"}` returns 201 and `{"id": int, "incident_id": uuid, "kind": str, "text": str, "created_at": iso, "consumed": bool}`. Unknown incident: 404. Bad body: 422. Text is redacted like symptoms.
- `GET /incidents/{id}/guidance` returns a list of the same objects, oldest first.
- Each POST also writes an audit event: `event_type: "engineer_guidance"`, `actor: "reviewer:engineer"`, `payload: {guidance_id, kind, text}`.
- On the next `POST /incidents/{id}/investigate`, unconsumed guidance goes to the model as evidence items: `kind: "engineer_note"`, `origin: "engineer:<kind>"`, `scope/basis: static/declared`, content starting `ENGINEER-SUPPLIED NOTE (<kind>; typed by an engineer, not observed at runtime): ...`. The notes are stored in `/evidence`, so a diagnosis may cite them, and are then marked `consumed: true`. Retrieval does not see them; it runs on the collected evidence only.

## Review: request changes
`POST /incidents/{id}/review` also accepts `decision: "changes_requested"`. It is hash-bound like approve and reject: it needs `patch_sha256` when a patch is frozen (422 if missing, 409 if it does not match), and it needs `REVIEW_PENDING` (409 otherwise). The review row is stored, the incident moves `REVIEW_PENDING -> CREATED` (a transition event with `payload.decision = "changes_requested"`), and a non-empty `comment` is stored as `change_request` guidance. After that, `POST /investigate` is allowed again. The next review binds to the patch frozen in the new round. A patch from an earlier round can't be approved, and `approve` still needs `VERIFIED` in the current round.

## Progress (`GET /incidents/{id}/events`, poll it)
Audit events come in insert order (`id` ascending): `{id, incident_id, actor, event_type, from_state, to_state, payload, payload_sha256, created_at}`.

| event_type | when (real boundary) | payload |
|---|---|---|
| `investigation_started` | background job begins | `{engineer_guidance_pending}` |
| `transition` to `SNAPSHOT_LOCKED` | base commit fixed | `{base_sha}` |
| `transition` to `EVIDENCE_COLLECTED` | evidence stored | `{items}` |
| `transition` to `CONTEXT_RETRIEVED` | retrieval done | `{hits, ranked: [{path, kind, start_line, end_line, score, reasons}]}` (top 10) |
| `transition` to `DIAGNOSED` / `INCONCLUSIVE` | diagnosis submitted / abstained | `{evidence_ids, target, cause_class, rationale, confidence, model_usage, ...}` / `{reason}` |
| `sandbox_run` | each sandbox test run finished (during repair) | `{suite, passed, failed, timed_out, error}` (counts only) |
| `transition` to `PATCH_PROPOSED`, `VALIDATING`, `VERIFIED`/`UNVERIFIED` | written once the repair loop has finished | `{patch_sha256}`, `{}`, `{repro_before, repro_after, patch_sha256, outcome, reason}` |
| `transition` to `REVIEW_PENDING` | investigation finished | `{reason, outcome}` or `{cause_class}` |
| `missing_evidence` | after an abstention | `{missing_evidence: [str], reason}` |
| `investigation_failed` | job crashed | `{error, message}` |
| `engineer_guidance` | guidance posted | see above |
| `recorded_run` | showcase seed only (first event after `created`) | `{source_tag: "recorded TF-A4 run <case>", run_dir, provider, model, started_at, ...}` |

## Showcase data
`python -m traceforge.showcase_seed` replays the recorded runs in `backend/traceforge/showcase_data/*.json` into an empty database through the normal transitions and guards. It does nothing if any incident already exists. The fixture is rebuilt with `scripts/build_showcase_fixture.py`, which drops all hidden-test data. The API image runs the seed after `alembic upgrade head` when `TRACEFORGE_SHOWCASE_SEED=true`. Incident timestamps are the seed time. The recording time is in `recorded_run.payload.started_at`.
