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
| Config keys | `cfg:<KEY>` nodes from Compose and `.env`; `reads_config` / `declares_config` edges. With `TRACEFORGE_TOML_GRAPH=on`, every TOML key, table and array element is a `toml:<file>::<dotted.key>` node (`codeintel/toml_config.py`, parsed with `tomllib`), with its line range, value, type and precedence, linked to the settings field it sets | TOML: implemented, tested, opt-in (see §5) |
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

**Limitation.** The v5 diagnosis schema holds **one** target. Multi-file faults therefore verify in only 1 of 13 cases (measured, G1).

**Opt-in extension (`TRACEFORGE_MULTI_TARGET=on`, `agent/multi_target.py`).** The diagnosis may add at most 2 secondary targets, each with a reason and evidence ids. A secondary must be a different, existing symbol on a permitted path (or a config key that passes the same grounding rule). Invalid secondaries are dropped, never patched. The scope check accepts an edit if the primary's rule or one valid secondary's rule accepts its file; the 2-file and 60-line patch limits are unchanged. Implemented and tested (13 unit tests); the end-to-end result is in §8.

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

With `TRACEFORGE_TOML_GRAPH=on` (`results/d4/incremental_index_toml.json`, same script with `--toml`, 479 chunks cold):

| Step | Chunks embedded | Reused | Sync time |
|---|---|---|---|
| Cold | 473 | 0 | 25.69 s |
| Warm, no change | 0 | 479 | 0.03 s |
| Edit one TOML value (`lab/billing/defaults.toml`) | 1 | 476 | 0.14 s |
| Rename the TOML file | 8 (7 bound keys change their note, 1 new) | 469 | 0.84 s |
| Delete the TOML file | 7 (their notes lose the file) | 469 | 0.62 s |

A TOML edit reaches the index through the settings-field chunk it is bound to, so only that chunk is re-embedded. Measured once on a copy of `lab/`; `verify` reported 0 problems at every step.

### What is missing

1. **The live path rebuilds the code graph without the per-file facts cache.** `retrieval/sources.py` calls `build_graph(..., cache_dir=None)`. A full build takes about 0.22 s on the lab repo, so the gain from enabling the cache is small. The file is in the RC1 fingerprint and was left unchanged.
2. **Re-index trigger.** `python -m traceforge.index watch --repo <path>` polls a cheap repository fingerprint (git HEAD plus `git status --porcelain`, or a file mtime/size walk outside git) and runs an incremental sync only when it changes, using the per-file facts cache. Implemented and tested (`tests/index/test_watch.py`); no git hook is installed.
3. **TOML configuration** is parsed only when `TRACEFORGE_TOML_GRAPH=on`. Bound TOML keys are attached to their settings field's chunk (a `# declared in` note with the line range, value, type and precedence, e.g. `init > env BILLING_TAX_RATE > this file > class default`), so they are reachable by the walk without new index units. A TOML key with no settings field becomes its own chunk. Offline replay on TF-A4 test (`results/a4_retrieval/v1.1/toml_graph_replay.json`): condition A R@10 0.745 → 0.802 (+0.057, 95% CI [0.019, 0.104], 6 gained, 0 lost); on the 23 TOML-located faults 0.783 → 0.957. Condition B: −0.019 (CI [−0.057, 0.019]), not significant.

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
| Single agent, deterministic validators | `agent/` | Cheap, auditable | Cost measured: $4.57 for 6,018 requests across the whole A4 campaign | Abstains more |
| Showcase replays | `showcase_seed.py`, `api/index.py` | Public demo with no keys and no cost | Seeded ids are deterministic (uuid5) | Read-only (POST → 403) |

## 7. Status summary

| Capability | Status |
|---|---|
| Hybrid retrieval, graph walk, anchors, ranking | Implemented, tested, measured |
| Incremental embedding index | Implemented, tested (`tests/index`), measured |
| Facts cache in the live graph build | Implemented; enabled when `TRACEFORGE_GRAPH_CACHE` is set (the live path itself is fingerprinted and unchanged) |
| TOML config in the graph | Implemented (opt-in), tested, measured offline (R@10 +0.057) |
| Re-index trigger (`index watch`) | Implemented, tested |
| Layered-config scope rule (`declared`) | Implemented (opt-in), tested, evaluated end to end (G1+cfg+declscope 66/106, §8) |
| RC2 diagnosis-to-repair fixes (`agent/repair_v2.py`) | Implemented (opt-in), unit and end-to-end tested; measured once on the full split (85/106 ordinary verified; 21 gained, 3 lost; controls 16/26 as before; not held-out, fixes not ablated); no full-benchmark number |
| Attempt recovery (ADR 0006) | Implemented (opt-in), tested; measured once on the frozen split: 67/106 verified (+1 over 66/106, not significant; the 85/106 target was not reached) |
| Multi-target diagnosis | Implemented (opt-in), tested; end to end in §8 |
| Permission requests (ADR 0005) | Implemented (opt-in), tested; end to end in §8 |
| retrieved_config grounding | Implemented (opt-in), evaluated (59/106; controls 11/26), not default |
| Hash-bound review | Implemented, tested |
| Human evaluation | Done on 15 outputs by two raters; trust kappa 0.73, weighted kappa 0.80 to 0.83 (small sample) |
| Public deployment | Read-only replay; not interactive |
