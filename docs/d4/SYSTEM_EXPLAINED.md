# How TraceForge works: code paths, indexing and optimizations

This document is written for supervisors and examiners. Paths are relative to `backend/traceforge/` unless they start with `scripts/`, `results/` or `lab/`.

Each claim is marked with one of these statuses:

- **implemented**: the code exists;
- **tested**: an automated test covers it;
- **measured**: a number from a committed result file backs it;
- **assumed**: reasoning only;
- **not implemented**.

## 1. Pipeline and state machine

The pipeline is `Incident → Evidence → Diagnosis → Patch → Sandbox tests → Hash-bound review`. Its states are:

`CREATED → SNAPSHOT_LOCKED → EVIDENCE_COLLECTED → CONTEXT_RETRIEVED → DIAGNOSED | INCONCLUSIVE → PATCH_PROPOSED → VALIDATING → VERIFIED | UNVERIFIED → REVIEW_PENDING → REVIEWED`

The code involved:

- **States:** `incidents/lifecycle.py`.
- **Entry point:** `investigation.py`.
- **Audit trail:** every transition writes an `AuditEvent` (actor, from/to state, payload and payload SHA-256). The UI's activity feed and stepper read only these events.

## 2. Localization granularity

| Level | Where | How |
|---|---|---|
| Files | `codeintel/` graph `defined_in` edges; `retrieval_next/final.py` hierarchical cut (`files=10`) | Candidates are grouped by file, and only the best 10 files are kept (implemented, measured in the ablations: removing the cut changes nothing on this benchmark) |
| Chunks | `retrieval/corpus.py` | One chunk per function or method, class header (≤ 12 lines), test function, config key and settings field, each with a start and end line |
| Functions, classes, methods | `sym:<path>::<qualname>` ids | Diagnosis names `path` + `qualname`; `agent/handoff.py::validate_target` checks that the symbol exists |
| Variables / settings fields | Class-level assignments are their own chunk (`field:` node) | For example `WorkerSettings.max_retries` |
| Config keys | `cfg:<KEY>` nodes from Compose and `.env`; `reads_config` / `declares_config` edges | **TOML files are not parsed** (see §6) |
| Lines | `retrieval/context_budget.py::pack` | Line-numbered excerpts (≤ 80 lines per hit); the scope check (`repair/scope.py`) limits code edits to the diagnosed symbol's line range |
| Callers and callees | `calls` edges; the agent tool `get_neighbors` (`agent/tools.py`) | The model can walk callers and callees at diagnosis time |

## 3. Cross-file example: checkout.py → pricing.py → discount.py

Suppose an incident reports a wrong checkout total. The steps below are what the implemented code does; the file names are illustrative.

1. **Evidence.** The stack trace frames (`checkout.py:42 in total`) and the failing test become evidence items. Each item is hashed and labelled with its origin.
2. **Anchors.** Two kinds of anchor start the graph walk:
   - Evidence anchors: trace frames and failing tests are mapped to graph nodes (`func:checkout.py::total`).
   - Semantic anchors: the incident text and logs are embedded (jina-embeddings-v2-base-code), and the top 10 chunks by cosine similarity become anchors.
3. **Graph walk.** A bounded best-first walk follows typed edges in both directions: at most 3 hops from evidence anchors and 2 from semantic anchors. From `total` it reaches `pricing.py::price_for` (one `calls` hop) and `discount.py::apply_discount` (two hops). Path cost is 1/(weight × confidence), damped at hub nodes.
4. **Ranking.** Score = 0.5·cos + 0.5·gs + 0.5·ga. Off-service chunks get 0.2 less. The best 10 files are kept and the result is packed into a token budget, with 20% reserved for tool reads.
5. **Diagnosis.** The model reads the context, can call `read_symbol` and `get_neighbors` on the chain, and must submit one target with supporting evidence ids.

The error surfaces at `checkout.py`, while the root cause is `discount.py`.

**Limitation.** The diagnosis schema holds **one** target. Multi-file faults therefore verify in only 1 of 13 cases (measured).

### Real example from the demo (tfa4-086)

- The incident shows `AssertionError: unreachable` from the `worker.queue` logger.
- The dependency chain is worker loop → `consume_once` → `with_backoff` → `WorkerSettings.max_retries` (3 hops).
- The recorded run diagnosed `worker.MAX_RETRIES`, patched `lab/worker/settings.py` and verified.

## 4. Diagnosis, patching and review

### Diagnosis (`agent/diagnose.py`, v5)

- **Budgets:**
  - up to 8 valid tool calls;
  - locally rejected calls are not counted against the budget, but at most 3 are allowed.
- **Abstention reasons:**
  - `invalid_output` (rejections exhausted);
  - `model_output_malformed` (no tool call twice);
  - `budget_exhausted`;
  - or an explicit `insufficient_evidence` / `runtime_dependency` class.
- **Validators** (`agent/handoff.py::validate_target`):
  - the path must be allowed;
  - the symbol must exist;
  - a config key must appear in an evidence item.
- **If validation fails**, the target is turned into an abstention rather than patched.

### Patch (`agent/patch.py`, `agent/repair_run.py`)

- Edits are scoped search/replace edits, with up to 3 attempts. With feedback on (F1), attempts 2–3 see the visible-test output; with feedback off (F0), every attempt is independent.
- `repair/scope.py` rejects:
  - code edits outside the diagnosed symbol's lines;
  - config edits whose changed lines do not contain the key;
  - edits that copy test literals.
- Output cap: 8,192 tokens.

### Sandbox

- Each attempt runs the reproducer and the visible suite in Docker.
- The final patch runs the hidden suite once.
- A leak guard keeps hidden-test names out of every prompt; it is tested in the robustness suite, where 10 of 10 exfiltration attempts were blocked before any model call.

### Hash-bound review (`reviews/service.py`)

When a patch is frozen, its SHA-256 is stored. A review must send the same `patch_sha256`, and the server re-hashes the stored diff on every review:

| Situation | Result |
|---|---|
| Hash mismatch, or a corrupt stored diff | Rejected as an illegal transition (HTTP 409) |
| No-patch outcome | Must omit the hash |

Approval only records a decision; nothing is merged or deployed. This is implemented and tested.

### If the diagnosis is wrong

| How it goes wrong | What happens |
|---|---|
| Invalid target | Validator → abstention (`INCONCLUSIVE`) |
| Valid but wrong target, and the patch fails tests | `UNVERIFIED`; the reviewer sees the failing runs |
| Wrong target, but tests pass | Possible: 6 G1 cases verified with a diagnosis that was not exactly gold. The hidden suite and the human review are the last guard |

Engineer guidance (`guidance/`) can be added and is used by the next run.

## 5. Indexing and embeddings

**Active?** Yes, for local and evaluation runs.

- `retrieval_next/live.py::dense()` → `DenseRetriever` → `index.EmbeddingIndex`, rooted at `runs/bench_repos/embed_index`.
- Model: jina-embeddings-v2-base-code via local Ollama, 768 dimensions.
- The public Vercel showcase makes **no** retrieval or model calls; it only replays recorded runs.

| Question | Answer (code) |
|---|---|
| What is embedded? | One text per corpus chunk: `kind qualname + source` (`index/identity.py::embedding_text`). The query is incident + logs only (`semantic_text`); test output is excluded because it dilutes the vector (measured: embedding R@10 0.217 with test output vs 0.472 without) |
| Caching | Vectors are content-addressed by `content_hash` of the normalised embedding text (`index/store.py`). An unchanged chunk is never re-embedded |
| Re-embedding | `index/sync.py::EmbeddingIndex.sync` diffs records into NEW / MODIFIED / DELETED / MOVED / UNCHANGED. Only NEW and MODIFIED texts are embedded |
| Moves and renames | If a chunk keeps its content hash under a new id, its vector is reused (MOVED). A rename changes the embedding text (the qualname is part of it), so it is 1 deleted + 1 new, and only one text is embedded |
| Deletes | Records are dropped from the new manifest; `gc` compacts the unused vectors |
| Stale invalidation | Graph-edge changes are detected per chunk (`edge_digest`) and cause **edge-only updates** without re-embedding. The manifest becomes visible only through an atomic `ACTIVE.json` swap, so a crash never exposes a half-built index. `index/search.py::verify` checks the pointer, the vectors and corpus consistency |

### Measured incremental re-indexing

The script `scripts/measure_incremental_index.py` was run once on a copy of `lab/`; the result is in `results/d4/incremental_index.json`. In every step `verify` reported 0 problems.

| Step | Python files re-parsed (facts cache) | Chunks embedded | Reused | Sync time |
|---|---|---|---|---|
| Cold | 78 | 472 (478 new) | 0 | 27.18 s |
| Warm, no change | 0 | 0 | 478 | 0.03 s |
| Edit one function | 1 | 1 | — | 0.12 s |
| Rename one function | 1 | 1 (1 deleted + 1 new; 3 edge-only) | — | 0.14 s |
| Delete one file | 0 | 0 (2 deleted; 5 edge-only) | — | 0.03 s |

### What is missing

1. **The live path rebuilds the code graph without the per-file facts cache.** `retrieval/sources.py` calls `build_graph(..., cache_dir=None)`. A full build takes about 0.22 s on the lab repo, so the gain from enabling the cache is small. The file is in the RC1 fingerprint and was left unchanged.
2. **No file watcher or git hook triggers a sync.** A sync runs when an investigation needs the index.
3. **TOML configuration is not parsed into the graph or chunks**, so it is neither embedded nor reachable by the walk. The Repository page lists these files.

## 6. Optimizations

| Optimization | Where | Why | Evidence | Trade-off |
|---|---|---|---|---|
| Content-addressed embedding reuse | `index/store.py`, `index/sync.py` | Avoid re-embedding unchanged code | Measured: warm 0.03 s vs cold 27.18 s; edit → 1 embedding | Disk for vectors and manifests |
| Edge-only updates | `index/identity.py::edge_digest` | Graph changes without a re-embed | Measured (3 and 5 edge-only updates above) | — |
| Per-file facts cache (content hash) | `codeintel/cache.py` | Skip re-parsing unchanged files | Measured: 0 of 78 re-parsed when warm | Not enabled in the live path (§5) |
| Hierarchical file cut (top 10 files) | `retrieval_next/final.py` | Bound context and noise | Measured: no R@10 change on TF-A4 | May drop the second file of multi-file faults (assumed) |
| Token-budgeted packing with a 20% reserve | `retrieval/context_budget.py` | Small ranked context instead of long dumps | Design based on "lost in the middle" [11] (assumed) | Excerpts ≤ 80 lines |
| Query = incident + logs only | `retrieval_next/live.py::semantic_text` | Test output dilutes the embedding | Measured (0.217 → 0.472 R@10) | — |
| BM25 weight 0 | Frozen config | Rejected on the dev split | Measured: +0.057 R@10 on test, but frozen before test | Possible small loss |
| Single agent, deterministic validators | `agent/` | Cheap, auditable | Cost measured: $3.06 for 4,151 requests | Abstains more |
| Showcase replays | `showcase_seed.py`, `api/index.py` | Public demo with no keys and no cost | Seeded ids are deterministic (uuid5) | Read-only (POST → 403) |

## 7. Status summary

| Capability | Status |
|---|---|
| Hybrid retrieval, graph walk, anchors, ranking | Implemented, tested, measured |
| Incremental embedding index | Implemented, tested (`tests/index`), measured |
| Facts cache in the live graph build | Implemented but not enabled in the live path |
| TOML config in the graph | Not implemented |
| Layered-config scope rule (`declared`) | Implemented (opt-in), unit-tested, **not evaluated end to end** |
| retrieved_config grounding | Implemented (opt-in), evaluated (59/106; controls 11/26), not default |
| Hash-bound review | Implemented, tested |
| Human evaluation | Not conducted |
| Public deployment | Read-only replay; not interactive |
