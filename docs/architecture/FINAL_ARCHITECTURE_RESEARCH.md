# TraceForge: final architecture research and optimization study

| | |
|---|---|
| Research date | 5 Dec 2026 |
| Status | **Research only: nothing is implemented.** No production code, frozen dataset or existing result was changed. Every recommendation waits for the owner's approval. |
| Baseline | The evaluated final hybrid (`backend/traceforge/retrieval_next/final.py`, config `results/a4_retrieval/v1.1/hybrid_config.json`, results `results/a4_retrieval/ANALYSIS.md`). It is preserved unchanged as the reference for every proposal below. |
| New computation done for this study | One offline pass over the hybrid's existing run files and cached signals (`hybrid_features/`), to classify its misses. No re-indexing, no LLM or API calls, no new experiment. |
| Evidence labels used in this document | **[Measured]** means measured in this repository (file cited). **[Paper]** means a peer-reviewed or preprint result reported by its authors and not reproduced here. **[Vendor]** is a company's claim about its own product. **[Opinion]** is an individual engineer's experience or argument. **[Unverified]** means a secondary source only, or a figure we could not check. |

---

## 0. How to read this

- Sections 1–2 describe what TraceForge is today and where the hybrid fails, using our own data.
- Sections 3–7 are research on incremental indexing, performance, diagnosis and repair, abstention, and external practice.
- Sections 8–10 compare architectures, propose one, and give a ranked, phased roadmap.
- Section 11 is the executive summary.

A note on the error analysis (§2). It reads the hybrid's misses on the v1.1 **test** split. This is diagnosis only: it tells us *what kind* of failure dominates. No weight, threshold or rule is chosen from it. All tuning stays on the dev split (§10, Phase 2), as ADR 0004 requires.

---

## 1. Current architecture assessment

### 1.1 Component status

Legend:
- **Implemented**: code exists, is tested, and is used in the evaluated path.
- **Partial**: code exists, but is not wired in, or covers only part of the intent.
- **Missing**: no code.

| Stage | Component | Status | Where | What it does today | Gaps |
|---|---|---|---|---|---|
| Indexing | Code graph (functions, classes, fields, config keys, compose services, tests; calls, imports, reads_config, tests_covers, service edges) | Implemented | `codeintel/` | Python AST and compose parsing. Per-file facts are cached by content hash (`codeintel/cache.py`); only changed files are re-parsed. | The whole graph is **reassembled** from the facts on every build, because cross-file resolution is not incremental (`docs/research/graph-performance.md`). There is no symbol-level invalidation and no rename tracking. |
| Indexing | Chunk corpus (one chunk per function, class header, field or config key; TOML values attached) | Implemented | `retrieval/corpus.py` | Gives stable `hit_id`s used by every method and by the scorer. | Ids change on rename or move, so history is lost across renames. |
| Indexing | Incremental embedding index | Implemented (P5-S07) | `index/sync.py`, `identity.py`, `store.py` | Content-addressed vector cache. The manifest diff classifies each chunk as NEW, MODIFIED, DELETED, MOVED or UNCHANGED. Only changed content is re-embedded; a move reuses the vector; an edge-only change never re-embeds. An atomic `ACTIVE.json` swap gives readers a consistent snapshot. | No file watcher or background worker: sync is invoked explicitly. No incremental graph to go with it. Brute-force cosine search (fine at the current scale). |
| Indexing | Lexical index (BM25Okapi) | Implemented | `retrieval/lexical.py` | Rebuilt per tree, under 0.01 s per query [Measured]. | Not incremental, but cheap. |
| Retrieval | Semantic Anchor Discovery | Implemented (retrieval benchmark path) | `retrieval_next/final.py` + `scripts/tfa4_hybrid_features.py` | The top 10 dense hits (jina-embeddings-v2-base-code via Ollama) for the incident and logs become anchors, with strength equal to cosine. | Not in the `investigate` path. A single embedding model and a single query vector. |
| Retrieval | Evidence anchors (stack frames, failing tests to covered code, routes, config keys named in the evidence) | Implemented | `retrieval/anchors.py` | Used by both the product G arm and the hybrid. | — |
| Retrieval | Graph-Guided Retrieval | Implemented | `retrieval/pure_graph.py` (walk), `final.py` | Best-first walk over typed edges: 3 hops from evidence anchors, 2 from semantic anchors, with hub damping. | Edge weights are fixed by hand. Depth is fixed, not adaptive. Dynamic edges (getattr, DI, string dispatch) are unresolved. |
| Retrieval | Hierarchical filtering | Implemented, weak | `final.py` | Repository → service (off-service penalty) → file (keep the top 10 files) → symbol. | It never removed a gold item on v1.1 test (§2), but it also adds little: the dev-chosen file weight is 0. |
| Retrieval | Evidence-based ranking | Implemented | `final.py` | Linear sum of max-normalised cosine, evidence-graph and semantic-graph scores, with equal weights chosen on dev. | No learned or cross-encoder reranking, no calibrated score, no config-key-specific feature. |
| Retrieval | Abstention rules | Implemented (retrieval level) | `final.py:decide` | Requests access when a path is refused; reports a runtime dependency on an infrastructure signature with no in-process failure; abstains in A when no visible test fails. | It cannot detect missing files. In B it cannot separate insufficient evidence from a real fault. |
| Product retrieval | Arms L / G (BM25 plus forced anchors, plus graph features) | Implemented, **this is what the agent uses** | `retrieval/retrieve.py`, `agent/pipeline.py:168` | Feeds `ContextBundle` into diagnosis. | The evaluated hybrid is **not** wired into `investigate` (ADR 0004 §4.2 requires it). |
| Context | Token-budget packing | Implemented | `retrieval/context_budget.py` | Rank-order packing, line-numbered excerpts, de-duplicated spans, 20% reserve for agent reads. | Token counts are a chars/4 estimate. No relationship-aware packing (caller and callee are packed independently). |
| Diagnosis | LLM diagnosis with read-only tools (v5) | Implemented | `agent/diagnose.py`, `agent/tools.py` | Typed tools (`read_symbol`, `search_code` and others), path allowlist, size caps, 8 valid calls, claim validation, explicit `insufficient_evidence` abstention. | No explicit hypothesis list or verification step. No self-consistency. |
| Patch | Patch generation | Implemented | `agent/patch.py`, `repair/edits.py` | One LLM call producing SEARCH/REPLACE blocks. | Single candidate; no sampling or selection. |
| Patch | Scope and policy guards | Implemented | `repair/scope.py`, `repair/policy.py` | Edits only inside the diagnosed target; no test edits; D31 rule against special-casing test literals. | — |
| Validation | Sandbox | Implemented | `sandbox/runner.py` | Locked-down disposable container: reproducer about 3.7 s, visible suite 3.8 s, hidden suite 3.1 s [Measured, `experiment-performance.md`]. | — |
| Validation | Repair loop with visible-test feedback | Implemented | `repair/loop.py`, `repair/feedback.py` | Up to 3 attempts. By construction, feedback can only come from visible runs. | — |
| Validation | Hidden tests | Implemented | loop + feedback | Run once on the frozen final patch and never shown to a model. | — |
| Validation | Change-impact test selection | Partial (P5-S15) | — | GO on fixtures only. | Not used in the loop. |
| Validation | Regression-aware validation | Partial (P5-S17) | opt-in | Wired, never run with a live model. | — |
| Approval | Hash-bound human approval | Implemented | `reviews/service.py` | A review must quote the frozen patch's sha256, and the diff is re-hashed. Nothing applies or deploys automatically. | No re-validation trigger if the base changes after approval (§5.E). |

### 1.2 What the evidence says about the current system

- **Retrieval [Measured, v1.1 test, 106 ordinary cases].** The hybrid scores R@10 0.745 under A and 0.632 under B, with MRR 0.329 and 0.309 and R@1 0.189 under both. It beats BM25, embedding-only and graph-only in both conditions (all paired p ≤ 0.005; `ANALYSIS.md`).
- **End-to-end repair [Measured, RC1, 12 cases × replicates, product G arm, not the hybrid].** 81% of case-runs were fixed and verified. There were no visible-suite regressions and no unsupported claims. Mean input per case was about 20k tokens, and 85–95% of wall time is model inference (`final-evaluation-report.md`, `experiment-performance.md`). The repair figures come from a small sample and predate the hybrid.
- **Latency [Measured, `hybrid_features`, median per query].**
  - Dense query: 0.21 s (Ollama embedding call plus brute-force search).
  - Graph walks: 0.08 s.
  - BM25: 0.007 s.
  - About 200 candidates per query.
  - Retrieval is less than 1% of case time, so model inference dominates.
- **Indexing [Measured].**
  - Cold embedding of 280 chunks: 34.3 s. A warm resync takes 0.03 s (`incremental-index-measurements.md`).
  - Graph: cold 0.2–1.3 s, incremental 0.2–0.3 s, peak RSS about 45–55 MB (`graph-performance.md`).

**Conclusion for §1.** The pieces of the intended architecture exist, but the **evaluated hybrid and the agent are not connected**. That gap matters more than any retrieval tweak, because A4's claims are about the system, and the system still runs the older L/G retrieval.

---

## 2. Retrieval error analysis (hybrid, v1.1 test, diagnostic only)

### 2.1 Method

For each of the 106 ordinary test cases under A and B, the hybrid's top 10 was compared with the resolved gold, using the cached candidate signals. Each miss was assigned the first cause that applies, in this order:

1. **Not discovered**: no gold id among the roughly 200 candidates from any channel.
2. **Hierarchical pruning**: the gold would be in the top 10 without file pruning.
3. **Cross-service gold**: all gold paths are in a service other than the case's.
4. **Ranking near miss**: gold is ranked 11–20 in the unpruned ranking.
5. **Graph did not reach**: gold is present only through cosine, with no graph signal.
6. **Ranking far**: gold is ranked below 20 although it has graph signal.

Secondary attributes were recorded too: whether the gold file is in the top 10, whether the gold is a config key, the type of the wrong rank-1 item, the anchor sources, and the case's challenge tags. The script ran from a scratch file and only read existing artifacts.

### 2.2 Results

| | A (27 misses / 106) | B (39 misses / 106) |
|---|---|---|
| Not discovered (no channel surfaced it) | 0 | 1 |
| Hierarchical pruning removed it | **0** | **0** |
| Cross-service gold | 0 | 0 |
| Ranking near miss (rank 11–20) | 11 (41%) | 13 (33%) |
| Graph never reached it (cosine only) | 4 (15%) | 8 (21%) |
| Ranking far (>20, graph reached it) | 12 (44%) | 17 (44%) |
| **Right file, wrong symbol** (gold file in the top 10) | 11 (41%) | 13 (33%) |
| **Gold is a config key** | 7 (26%) | **18 (46%)** |
| …and a code symbol was ranked first instead | 7 | 16 |

Hits by rank (number of hit cases whose gold first appears at that rank):

| Rank | A (79 hits) | B (67 hits) |
|---|---|---|
| 1 | 20 | 20 |
| 2 | 11 | 8 |
| 3 | 8 | 11 |
| 4 | 7 | 9 |
| 5–10 | 33 | 19 |

Most frequent challenge tags among misses (both conditions):

| Tag | Misses |
|---|---|
| indirect_dependency | 26 |
| generic_error | 18 |
| similar_symptom_pair | 16 |
| config_precedence | 15 |
| decoy_function | 12 |
| dynamic_relationship | 10 |
| misleading_semantic | 10 |

### 2.3 Mapped to the requested cause list

| Requested cause | Finding |
|---|---|
| Incorrect semantic anchors | Contributes to the 29 "ranking far" misses: walks start from the wrong neighbourhood, typically with the decoy_function, misleading_semantic and similar_symptom_pair tags. |
| Relevant symbols not discovered | Essentially absent: 1 of 66 misses. **Recall of the candidate pool is not the problem.** |
| Graph traversal missing relationships | 12 misses (cosine only), concentrated on indirect_dependency and dynamic_relationship. Config-precedence chains (env → settings field → default in TOML) are a recurring sub-pattern. |
| Hierarchical filtering removing files | **0.** The pruning rule is safe but also nearly inert. |
| Incorrect ranking | **The dominant cause: 53 of 66 misses** (near or far), plus 40% of hits sitting at ranks 5–10. |
| Insufficient or misleading evidence | B misses are 1.4 times the A misses. In B there are no evidence anchors (39 of 39 B misses had none), so ranking rests on one semantic channel. |
| Cross-service confusion | Not observed as a cause of gold loss. The off-service penalty works. |
| Other: config-key under-ranking | **The largest single identifiable pattern in B.** 18 of 39 misses have config gold, and in 16 of those a code symbol outranks the key. Function bodies embed closer to incident prose than a short `KEY = value` chunk. |

### 2.4 Biggest opportunities (ordered by the size of the error mass)

1. **Reranking the top 30–50.** Gold is almost always in the pool, and 24 misses sit at ranks 11–20. A stage that reorders the head of the list is the highest-leverage change.
2. **Config-aware scoring.** Promote a config key when the code that reads it is highly ranked: propagate a symbol's score to the keys it reads, and back. This targets 16 of 39 B misses.
3. **Graph coverage of config and indirect chains.** Precedence edges (env > TOML > default), and edges for dynamic dispatch where they can be resolved syntactically.
4. **Symbol choice within the right file.** 24 misses already have the right file. A second-stage pick among that file's symbols (by the reranker or by the LLM) could convert many of them.
5. **Hierarchy.** Leave it as it is. It is harmless and cheap, and making it more aggressive would only risk recall.

Caveat: these causes are a heuristic attribution from score positions. The miss list is in a scratch file only; it can be committed as an appendix if wanted. A human read of about 15 misses on the **dev** split should confirm the categories before any tuning (Phase 2).

---

## 3. Incremental indexing and graph maintenance

### 3.1 What exists already (strong foundation)

TraceForge already holds the hardest part, a content-addressed embedding store (`index/`):

- Each chunk's identity (`hit_id`) is separate from its content hash. The embedding text excludes the path and line numbers, so a file move keeps the vector, and a rename re-embeds because names carry meaning.
- An edge digest per chunk detects edge-only changes, which never re-embed.
- Per-commit manifests are immutable, and `ACTIVE.json` is swapped atomically. A query therefore never sees a half-written index, and a crash leaves the previous index intact.
- Measured [`incremental-index-measurements.md`]: a cold sync of 280 chunks takes 34.3 s; a warm sync takes 0.033 s and re-embeds nothing.

What is missing:
1. An **incremental graph** (today it is reassembled in full, about 0.2–1.3 s at the current scale).
2. **Change detection** that does not rehash every file.
3. **Dependency-aware invalidation** of *derived* data: anchors, caches and test maps.
4. **Background triggering.**

### 3.2 What each change requires

| Change | Parse | Re-embed | Graph update | Also invalidate |
|---|---|---|---|---|
| Edit inside one function body | that file | that chunk only (content hash changed) | that function's outgoing call, read and import edges | nothing else; callers' chunks are unchanged |
| Edit a signature or rename a function | that file | the renamed chunk (new id, new qualname) | delete the old node and its edges; add the new node. **Callers' edges now dangle**, so re-resolve the call sites in importing files | callers' edge digests (edge-only update, no re-embed) |
| Move a function to another file (same body) | both files | none: MOVED reuses the vector by content hash | node id changes, edges re-pointed; importers re-resolved | importers' edge digests |
| Add a file | that file | its chunks | new nodes; resolve its imports. Files that import the new module name (previously unresolved) gain edges | test map, if it is a test file |
| Delete a file | — | none (vectors are garbage-collected later) | remove nodes and incident edges; importers get unresolved edges | importers' edge digests; anything anchored on it |
| Rename a file | both paths | none, if the content is unchanged (MOVED) | node ids change; re-resolve importers | as for a move |
| Import changes | that file | none, unless the chunk text changed | that file's import edges, and call edges whose resolution depends on them | — |
| Config value changes (TOML, `.env`, compose) | that config file | the config-key chunk (its text includes the value since 4 Dec) | none, unless keys are added or removed | none |
| Config key added or removed | config file | that key's chunk | `declares_config` and `reads_config` edges for readers of that key name | settings fields that read it |
| Cross-service dependency change (compose `depends_on`, env wiring) | compose file | none | service edges | service-level anchors |
| Dependency (library) version bump | — | none | none for our graph (we do not index site-packages) | the sandbox image; re-run tests |

**Rule of thumb.**
- Re-embedding is always **per changed chunk**, never per dependency, because the embedding text is local to the chunk.
- Graph work is **the changed file plus the files that import it**, one level, because Python name resolution in our builder is import-scoped.
- Only a change to a widely imported module name (for example `app/settings.py`) fans out widely. That is still cheap at the current scale (sub-second).

### 3.3 Approaches compared

| Approach | How it works | Pros | Cons | Who uses it (verifiable) | Fit |
|---|---|---|---|---|---|
| **Content-hash chunk cache plus manifest diff** (ours) | Hash each chunk's normalised text; embed only unseen hashes | Exact; no model calls for unchanged code; survives moves | Needs a full rehash scan unless paired with a tree diff | Cursor caches embeddings by chunk content [Vendor: [Cursor blog, 27 Jan 2026](https://cursor.com/blog/secure-codebase-indexing)] | **Keep.** Already built. |
| **Merkle tree over files and directories** | Hash files, then directories from their children; compare roots, descend only into changed subtrees | Change detection becomes O(changed paths) | One more structure to maintain | Cursor uses a Merkle tree to find changed files and syncs only those [Vendor, same post] | **Adopt cheaply.** In a git repo, `git diff --name-status <old> <new>` (or `git status` for the working tree) gives the same thing for free, including rename detection (`-M`). |
| **git-based diff** | Use git's own index and rename detection | Zero new code for detection; renames come from similarity | Uncommitted edits need `git status`; non-git trees need the hash fallback | standard practice | **Primary detector**, with our per-file hash as the fallback. |
| **Tree-sitter incremental parsing** | Re-parse only the edited byte ranges of a syntax tree | Fast for editor-speed keystrokes; multi-language | Syntax only: no name resolution, which is the real bottleneck [Vendor/engineering: [Sourcegraph SCIP announcement](https://sourcegraph.com/blog/announcing-scip)] | Aider repo map, Cursor chunking, GitHub stack graphs | **Not needed now.** Python `ast` on a whole changed file takes milliseconds. Revisit only for multi-language support. |
| **Stack graphs** | Name-binding graph built per file from syntax, so files can be indexed independently and resolved at query time | Truly incremental cross-file resolution | Per-language rule files are a maintenance burden [Unverified, third-party] | GitHub code navigation [Paper: [arXiv 2211.01224](https://www.arxiv.org/pdf/2211.01224)] | Over-engineering for one language and a few thousand symbols. |
| **SCIP indexes** | Per-file symbol and occurrence documents; the server merges them | Standard format; per-file replacement | Indexers are batch tools; Sourcegraph still lists incremental monorepo indexing as ongoing [Vendor: [SCIP](https://github.com/sourcegraph/scip)] | Sourcegraph | Not needed at our scale. |
| **Our per-file facts plus import-scoped re-resolution** (proposed extension) | Keep the cached facts; on change, re-parse the changed files and re-resolve only edges whose source is in a changed file, or whose target name is defined or removed in one | Reuses `codeintel/cache.py`; exact for Python import-scoped resolution | Needs a reverse import index; dynamic edges stay unresolved | — | **Recommended.** |
| **File watcher** (watchdog / OS events) plus debounce | Collect events for 300–1000 ms, then sync once | Near-real-time freshness | Event storms (git checkout, formatters) need debouncing; Windows path quirks | Common in IDE tools [Opinion] | **Optional.** For TraceForge's incident workflow, sync on **incident creation** against a commit is enough and fully reproducible. |
| **Agentic search with no index** (grep, ls, read) | The agent searches live files with ripgrep | Never stale; no indexing cost | More tool calls and tokens per query [Opinion: [Zilliz](https://zilliz.com/blog/why-im-against-claude-codes-grep-only-retrieval-it-just-burns-too-many-tokens)] | Claude Code dropped an early RAG and vector setup for agentic search [Unverified secondary accounts of a Latent Space interview: [labuladong](https://labuladong.online/en/interview/agent/coding-agent-rag/)] | TraceForge already has `search_code` in v5. Keep it as a **complement**, not a replacement: our measured embedding-only vs hybrid gap shows structure helps. |

### 3.4 Recommended incremental design

```
            git diff --name-status -M  (or per-file hash scan for non-git trees)
                                   │ changed paths: A/M/D/R
                                   ▼
   ┌───────────────────── Snapshot builder (per commit or working-tree hash) ─────────────────────┐
   │ 1. Facts:  re-parse A/M/R files only        (codeintel/cache.py, exists)                      │
   │ 2. Graph:  drop nodes/edges owned by D/M/R files; add new facts;                              │
   │            re-resolve edges of files that import a changed module (reverse import index: NEW) │
   │ 3. Corpus: rebuild chunks for changed files; carry the others over by id                      │
   │ 4. Embed:  EmbeddingIndex.sync(chunks) → only unseen content hashes embedded   (exists)       │
   │ 5. Derived: invalidate test map / anchors / BM25 for changed files                            │
   │ 6. Publish: write manifest <commit>; atomic swap ACTIVE.json → readers switch at once (exists)│
   └──────────────────────────────────────────────────────────────────────────────────────────────┘
   Readers (retrieval for an incident) always pin one manifest; an in-flight query never mixes snapshots.
```

- **Versioned snapshots.** An incident is pinned to `base_sha` (already true for the agent). The index is keyed by commit, so concurrent developer changes produce new manifests and never mutate the one in use.
- **Renames.** Use git's rename detection plus content-hash MOVED matching (exists) to carry vectors over. Graph nodes get new ids, and old ids are deleted in the same atomic publish, so no stale symbol survives.
- **Garbage.** Run `gc("active")` periodically. Vectors of deleted chunks remain as harmless cache entries until then; that is already the design.
- **Expected cost [estimate, from measured parts].**
  - A one-file edit: re-parse in milliseconds; graph patch well under the current 0.2–0.3 s full reassembly; re-embedding 1–5 chunks at about 0.12 s each (34.3 s / 276 texts).
  - Total: about 1 s with the local model.

---

## 4. Retrieval performance and scalability

| Lever | Current [Measured] | Recommendation | Expected effect | Cost |
|---|---|---|---|---|
| Query embedding | 0.21 s median via Ollama HTTP | Keep the model resident (`keep_alive`); batch the anchor and evidence texts into one call | Lower tail latency; already sub-second | trivial |
| Vector search | Brute-force cosine over a few hundred to thousands of vectors (numpy) | **Keep brute force** up to about 100k vectors. Brute-force sqlite-vec scans 100k × 384-dim in about 68 ms [Vendor benchmark: [sqlite substack](https://marcobambini.substack.com/p/the-state-of-vector-search-in-sqlite)]. Consider sqlite-vec or LanceDB only for multi-repo scale | No change needed now | none |
| Vector storage | float32 `.npz` shards, content-addressed | Optional float16 or int8 quantisation if storage matters (halves or quarters it) | Small recall risk; measure on dev | low |
| Graph storage and traversal | networkx in memory, about 45–55 MB peak RSS for the lab; walks 0.08 s | Keep networkx. Cache walk results per anchor per snapshot (anchors repeat across queries) | Walks become near-free on repeat | low |
| Initial indexing | 34 s per 280 chunks with jina v2 on CPU/GPU via Ollama | Batch size tuning, GPU if available, parallel per service; the cache is shared across branches by content (as Cursor reuses teammates' indexes [Vendor]) | Linear speedups; cold index is paid once per content | low |
| Incremental indexing | Graph reassembles fully | §3.4 import-scoped re-resolution | Sub-second updates | medium |
| Caching | Embedding cache by content; evidence cache keyed by inputs | Add a **query-result cache** keyed by (manifest sha, query hash, config) | Repeat queries in evaluation are free | low |
| Parallelism | Sharded evaluation (3–4 workers) | Same for indexing (per-file parse is embarrassingly parallel) | | low |
| Monorepos and many services | Service field per chunk; off-service penalty | Partition the index per service namespace, plus a shared-config namespace; build the graph per service with cross-service compose and env edges | Bounded memory per query | medium, only when needed |
| External services (hosted vector DBs, embedding APIs) | none | **Not recommended.** No accuracy benefit at our scale; adds cost, latency and data-exposure risk | — | — |

**Bottom line.** Retrieval is under 1% of incident wall time. Performance work should go to (a) incremental graph updates for freshness and (b) the LLM stages, where 85–95% of the time goes (§5).

---

## 5. Full diagnosis and repair pipeline research

### A. Context construction

| Technique | How it works | Evidence | Fit for TraceForge |
|---|---|---|---|
| Rank-ordered budget packing (current) | Top-ranked chunks until the budget is used | [Measured] RC1 averages about 20k input tokens per case | Keep as the base |
| **Relationship-aware packing** | Pack a chunk with its one-hop caller or callee and the config key it reads, as a single unit, with an explicit "reads KEY" or "called by X" line | Repo-map style structure summaries: Aider ranks files by PageRank over a reference graph and fits a token budget [[DeepWiki on Aider](https://deepwiki.com/Aider-AI/aider/4.1-repository-mapping)]. Its benefit claims are [Opinion] | **Recommended.** Directly targets the config-key miss pattern (§2.2): the LLM sees key, reader and value together |
| Hierarchical skeletons | Give file and class outlines first; the LLM requests bodies | Agentless localizes files → classes/functions → lines [Paper: [Agentless, arXiv 2407.01489](https://arxiv.org/abs/2407.01489v1)] | Partially present (code map plus `read_symbol`). Keep |
| Log compression | Deduplicate repeated lines, keep ERROR/WARN plus the first and last N lines and the stack frames | Standard practice [Opinion] | Low effort; reduces tokens on long logs |
| LLM-based context compression | A model summarises the context | Costs tokens and can drop the key line | Not recommended |

### B. Root-cause diagnosis

| Technique | How it works | Evidence | Fit |
|---|---|---|---|
| Tool-using read-only agent with validated submission (current v5) | Bounded tool calls, then a schema-checked diagnosis with claim checks | [Measured] RC1: class correct in 29–31 of 32 runs, exact target in 25–26 of 29, 0 unsupported claims | Keep |
| **Graph-guided agent navigation** | The agent gets tools to traverse the code graph (callers, callees, readers of key K) instead of only reading files | LocAgent reports +12% Pass@10 issue resolution [Paper: [LocAgent, ACL 2025](https://aclanthology.org/2025.acl-long.426)]; CoSIL builds the call graph during search [Paper: [CoSIL, arXiv 2503.22424](https://arxiv.org/abs/2503.22424v2)]; OrcaLoca reports a 65.33% function match on SWE-bench Lite [Paper: [arXiv 2502.00350](https://arxiv.org/abs/2502.00350v2)] | **Recommended.** We already have the graph. Adding `graph_neighbours(symbol)` and `config_readers(key)` tools is cheap |
| Explicit hypotheses plus verification | The model lists 2–3 candidate root causes with predicted observable consequences; each is checked against evidence or a visible test before submission | Reasoning-guided localization reports +12.8% end-to-end in Agentless (from a search snippet, [arXiv 2502.15292](https://arxiv.org/html/2502.15292v1)) [Paper, unverified detail] | Experimental; costs 1–2 calls |
| Self-consistency or sampling | Several diagnoses, majority vote | Raises cost proportionally | Only if dev shows unstable diagnoses |
| LLM reranking of the retrieval top-k | The LLM orders the top 20 symbols before diagnosis | Common in localization pipelines (Agentless-style) [Paper] | Overlaps with B tools; evaluate against a local cross-encoder (§7) |

### C. Patch generation

| Technique | Evidence | Fit |
|---|---|---|
| SEARCH/REPLACE edits scoped to the diagnosed target (current) | [Measured] RC1: 0 visible regressions; scope guard born from a real failure (shop_api-013) | Keep |
| Multiple candidates plus test-based selection | Agentless generates reproduction tests and selects patches by majority voting with regression tests [Paper, per [TestPrune, arXiv 2510.18270](https://arxiv.org/abs/2510.18270)] | Experimental. Our repair already succeeds at attempt 1 when it succeeds (RC1). Spend tokens here only if dev shows wrong-patch failures |
| Multi-file and config repairs | Scope check already supports config-key diagnoses | Extend the scope to "diagnosed key + its reader" pairs when the diagnosis names both |
| Iterative repair with feedback | [Measured] RC1: L1/G1 equal to L0/G0 (feedback never needed) | Keep at 3 attempts; no change |

### D. Patch validation

| Technique | Evidence | Fit |
|---|---|---|
| Visible reproducer plus visible suite plus one hidden run (current) | [Measured] about 15 s of sandbox time per 1-attempt case | Keep |
| **Change-impact test selection** (run tests covering the changed symbols first, then the full suite once) | P5-S15 GO on fixtures [Measured]; regression tests add 8–13% relative resolution in agent systems [Paper: TestPrune] | Recommended: faster feedback on attempts 1–2, full suite before freeze |
| Reproduction tests generated by the model | Reproduction tests contribute most to resolution in one 2026 study [Paper, snippet only: [arXiv 2604.07789](https://arxiv.org/html/2604.07789v1)] | TF-A4 cases come with a reproducer; for real incidents it is the key missing input. Future work |
| Rollback | Worktrees are disposable; nothing is applied to the real repository | Already safe by design |

### E. Human approval and safety

- **Current (strong).** The approval quotes the patch sha256, the diff is re-hashed (`reviews/service.py`), nothing auto-applies, and hidden tests cannot leak into feedback by construction.
- **Gap 1: base drift.** Bind the approval to the tuple **(patch sha, base_sha, validation-run id)**. If the base moves, mark the approval stale and re-run validation on the new base before it can be used.
- **Gap 2: post-approval edits.** Any edit produces a new hash, so a new review is required. Today this is implicit; make the state transition explicit.
- **Access boundaries.** The hybrid's `request_access` already names the refused path. The tool allowlist must enforce the same `.traceforge/access.json`, so the agent cannot read around a refusal.

### Where repair success, latency and cost can actually move

- **Tokens.** About 20k per case in RC1. Relationship-aware packing plus log compression is likely to reduce them, with no loss expected; that needs measuring on dev.
- **Latency.** Inference dominates. Fewer, better-targeted calls (graph tools instead of repeated file reads) are the lever. Retrieval speed is not.
- **Accuracy.** Exact-target diagnosis (25–26 of 29) is the ceiling for repair, so better localization feeds straight through. The A4 hybrid lifts R@10 by about 0.18 over the product's BM25 arm on the same cases.

---

## 6. Abstention and reliability

### 6.1 Observed [Measured, v1.1 test, `hybrid_abstention.json`]

| Situation | A | B | Root issue |
|---|---|---|---|
| Access denied (3) | 3/3 request access, naming the path | 3/3 | solved |
| Infrastructure failure (10) | 10/10 | 10/10 | solved (signature rule) |
| Insufficient evidence (10) | 10/10 abstain (no visible failure) | **1/10** (9 answered) | B has no signal that separates a no-fault report from a fault |
| Missing file (3) | **0/3** | **0/3** | absence is invisible in evidence |
| False abstention on fault cases | 0 | 4 (infra-like logs on code faults) | |

### 6.2 Recommended decision policy (ordered gate; each step is cheap before the expensive ones)

1. **Access gate (deterministic).** A refused path is relevant if it is in the candidate pool's files, or named in evidence → `request_access(path)`. Exists.
2. **Reproducibility gate (sandbox, about 4 s).** Run the visible reproducer or suite on the base before any LLM call.
   - Nothing fails, with no infrastructure signature → `abstain: cannot reproduce` (this is what makes A work).
   - **For B-like real incidents, run it anyway**: the sandbox is cheap and turns B into A. Recommended product behaviour.
3. **Infrastructure gate.** An infrastructure signature on a non-INFO line, with no in-process failure → `runtime_dependency`. If the visible tests also fail in-process, prefer the code path; that is the current rule.
4. **Evidence-completeness gate (new, targets missing files).** Detect references that do not resolve in the snapshot:
   - imports of modules absent from the tree;
   - config keys read with no declaration or value;
   - stack-frame or test-covered paths missing from the tree;
   - routes registered by an absent module.

   The graph builder already records unresolved edges (`UNKNOWN_PREFIX`). A rule "anchored region has an unresolved import or key whose target is absent" → `request_evidence(missing name)`. Testable on the 3 missing-evidence cases **only after** building dev analogues (there are none in dev today).
5. **Confidence gate.**
   - **Retrieval:** use score margin (top-1 minus top-2) and agreement between channels (cosine top vs graph top), not raw cosine. Max cosine does not separate controls from faults [Measured, §1 of the hybrid work].
   - **Diagnosis:** the LLM's validated claims must cite evidence ids, which exists. Add an "unsupported link" check: if the diagnosis target is not reachable in the graph from any evidence anchor within k hops, require a further read or abstain.
   - **Calibration literature:** post-hoc calibration for program repair is unreliable without fine-grained signals [Paper: [arXiv 2604.06723](https://arxiv.org/html/2604.06723)]. Google's dual-LLM "abstain before repair, validate after" policy targets reviewer noise [Paper: [Abstain and Validate, arXiv 2510.03217](https://arxiv.org/abs/2510.03217v1)].
   - **Recommendation:** fit thresholds on dev only, report coverage and risk curves, and do not claim calibration without an ECE measurement.
6. **Repair gate.** Never patch after an abstention or access request. A patch must stay inside the diagnosed scope (exists).

---

## 7. Industry and academic comparison

### 7.1 Techniques evaluated against TraceForge

Each row covers: what it is, the evidence and its type, the costs, the effort, and the verdict.

**Hierarchical localization (file → symbol → line)**
- Evidence: Agentless, 32% on SWE-bench Lite at $0.70 per issue in v1 [Paper: [arXiv 2407.01489](https://arxiv.org/abs/2407.01489v1)].
- Costs: a few LLM calls.
- Effort: we have the file and symbol hierarchy without an LLM.
- Verdict: **already matched**. Our pruning is safe (0 losses) but inert.

**Graph-guided agent navigation**
- Evidence: LocAgent [Paper, ACL 2025]; CoSIL [Paper, ASE 2025]; OrcaLoca [Paper].
- Costs: more tool calls, fewer blind reads.
- Effort: low (tools over the existing graph).
- Verdict: **adopt (experiment)**.

**Cross-encoder or LLM reranking of the top-k**
- Evidence: Qwen3-Reranker-0.6B reports 73.42 on MTEB-Code, and the 4B/8B models about 81 [Paper: [Qwen3 Embedding, arXiv 2506.05176](https://arxiv.org/abs/2506.05176)]. A 2026 paper notes code benchmarks rarely evaluate reranking at all [Paper: [arXiv 2605.04615](https://arxiv.org/pdf/2605.04615)].
- Costs: 30–50 pairs per query. A 0.6B model locally is about seconds on CPU and well under a second on GPU [estimate, unmeasured].
- Effort: medium.
- Verdict: **top experiment**. It targets 53 of 66 misses.

**Better code embedding model**
- Evidence: jina-code-embeddings-0.5b reports 78.72% average on MTEB Code [Vendor: [Jina](https://jina.ai/en-US/models/jina-code-embeddings-0.5b/)]; Qwen3-Embedding-0.6B reports 75.41 [Paper]. Our jina-v2-base-code is older. CoIR shows code retrieval is still hard, with overfitting concerns [Paper: [CoIR, arXiv 2407.02883](https://arxiv.org/abs/2407.02883v1)].
- Costs: re-embed once (34 s per 280 chunks scale); local.
- Effort: low (the index is model-namespaced).
- Verdict: **experiment** on dev. Benchmark gains on CoIR or MTEB do not transfer automatically to incident→code queries.

**Query expansion (LLM writes a hypothetical code or config snippet, HyDE-style)**
- Evidence: general IR evidence; none specific to incident→code found.
- Costs: one LLM call per query.
- Effort: low.
- Verdict: **experiment, low priority**. It conflicts with ADR 0004's "local anchor discovery, no API".

**Multi-vector or late interaction (ColBERT-style)**
- Evidence: strong in general IR; no verified code-incident evidence found.
- Costs: storage of 10–100× the vectors; new index type.
- Effort: high.
- Verdict: **not worth it now**.

**Agentic grep search only (no index)**
- Evidence: Claude Code moved from RAG to agentic search [Unverified secondary]. A small author benchmark found BM25-ranked grep comparable to RAG [Opinion: [ITNEXT](https://itnext.io/codebase-rag-vs-grep-for-ai-coding-agents-the-same-grep-hits-scored-10-30-or-34-of-40-5f8738c2e766)]. A paper reports ripgrep-driven localization is comparable to graph methods in preliminary experiments [Paper, preliminary: [arXiv 2601.23254](https://arxiv.org/pdf/2601.23254)].
- Costs: tokens per search.
- Effort: exists (`search_code`).
- Verdict: **keep as a complement**. Our own data shows lexical-only is 0.18–0.20 R@10 below the hybrid.

**Repo map (PageRank over the reference graph, budgeted)**
- Evidence: Aider [engineering doc, benefit claims are Opinion].
- Costs: negligible.
- Effort: low.
- Verdict: **adopt for context** (a personalised PageRank seeded by anchors is a drop-in variant of our walk).

**Merkle or content-hash incremental indexing**
- Evidence: Cursor [Vendor].
- Costs: tiny.
- Effort: we already have content hashing.
- Verdict: **adopt git-diff detection**.

**Reproduction-test generation and regression selection**
- Evidence: TestPrune +8–13% relative resolution [Paper, snippet].
- Costs: sandbox time.
- Effort: medium.
- Verdict: selection yes (P5-S15); generation later.

**Pre-repair abstention plus post-patch validation**
- Evidence: Google Abstain-and-Validate [Paper].
- Costs: one extra call.
- Effort: low.
- Verdict: our deterministic gates already do the pre-repair part for free; add the "unsupported link" check.

### 7.2 What practitioners report (opinions, clearly labelled)

- **Index vs no index** [Opinion]. Several engineers argue an index pays off only for large, stable, frequently queried repos, while grep wins on small, fast-changing ones ([Medium, Behl](https://medium.com/@jhanavibehl/code-retrieval-grep-rag-or-both-706cdefd0b70); [labuladong](https://labuladong.online/en/interview/agent/coding-agent-rag/)). A vector-DB vendor argues the opposite on token cost ([Zilliz](https://zilliz.com/blog/why-im-against-claude-codes-grep-only-retrieval-it-just-burns-too-many-tokens)). TraceForge's measured result sides with *structure plus semantics* over either pure approach.
- **Chunking** [Opinion]. A recurring complaint is that arbitrary chunks split a definition from its usage ([akitaonrails](https://akitaonrails.com/en/2026/04/06/rag-is-dead-long-context/); [JetBrains AI blog](https://blog.jetbrains.com/ai/2026/09/building-a-rag-pipeline-for-semantic-code-search-a-developer-diary-and-field-notes/)). TraceForge chunks by AST symbol and links usage through the graph, which addresses this.
- **Continue.dev** discusses the accuracy limits of codebase retrieval ([blog](https://blog.continue.dev/accuracy-limits-of-codebase-retrieval)) [Vendor/Opinion].
- **No Reddit threads were retrieved** in this search budget. Reddit-specific claims are therefore absent rather than invented.

### 7.3 What we could not verify

- Exact production architectures of commercial tools beyond their own blog posts.
- Any reranker's accuracy on incident→code queries.
- Real-time indexing latency figures from vendors.
- The original Claude Code RAG statement (only secondary accounts were found).

---

## 8. Architectural alternatives

| | **Alt 1: Current hybrid, tuned** | **Alt 2: Hybrid + local reranker + config-aware scoring + graph tools for the agent** (recommended) | **Alt 3: Agentic-first (grep and graph tools, no embeddings)** | **Alt 4: LLM-in-the-loop localization (Agentless/LocAgent style)** |
|---|---|---|---|---|
| Retrieval accuracy | baseline (R@10 0.745 / 0.632) | expected higher on R@1/MRR (targets 53 of 66 misses), needs dev evidence | likely lower in B (lexical-only is −0.20) | potentially highest; unproven on our data |
| Repair accuracy | bounded by diagnosis (25–26 of 29 exact) | + better context and tools | depends on model | depends on model |
| Indexing speed | seconds | same + reranker model load | none | same as Alt 1 |
| Incremental efficiency | per-chunk embeddings; full graph reassembly | + import-scoped graph updates | n/a (always live) | same as Alt 2 |
| Query latency | about 0.3 s | about 0.3 s + reranker (≤ 1–3 s local, est.) | many tool calls | several LLM calls (10–100 s) |
| Memory | about 50 MB graph + vectors | + 0.6–1.5 GB reranker model | minimal | as Alt 1 |
| Scalability | fine to about 100k chunks | same | degrades with repo size (tokens) | token cost grows |
| Implementation difficulty | low | medium | low | medium-high |
| Reliability | deterministic | deterministic retrieval; LLM only in diagnosis | non-deterministic search | non-deterministic |
| Operational complexity | Ollama | Ollama (+ one local model) | none | API budget |
| API and infra cost | 0 | 0 | tokens | high tokens |

**Keep simple.**
- The vector store (brute force).
- Graph storage (networkx).
- The hierarchy rule.
- Change detection (git diff).
- Approval.

**Spend complexity on.**
- Reranking of the head of the list.
- Config-aware scoring and packing.
- Graph tools for the diagnosing agent.
- Import-scoped incremental graph updates.

---

## 9. Recommended optimized architecture

```
                          ┌──────────────────────── INDEXING (per commit / working tree) ─────────────────────────┐
 repo change ─► git diff -M / hash scan ─► changed files ─► AST facts (cached) ─► graph patch (import-scoped)    │
                          │                                             └─► symbol chunks ─► content-hash embed │
                          │                                                     (only unseen hashes)            │
                          │  manifest<commit> + graph<commit> ─► atomic ACTIVE swap (readers pin a snapshot)    │
                          └─────────────────────────────────────────────────────────────────────────────────────┘
 incident ──► EVIDENCE: logs, trace, health, visible reproducer/suite run on base (sandbox, ~4 s)
                 │
                 ▼
         GATES 1-3: access refused? ─► request_access(path)
                    nothing reproduces & no infra? ─► abstain
                    infra signature & no in-process failure? ─► runtime_dependency
                 │
                 ▼
 RETRIEVAL (local, deterministic, ~0.3 s + rerank)
   Semantic Anchor Discovery (incident+logs → top-k symbols)  +  evidence anchors (tests, frames, routes, keys)
        └─► Graph-guided walks (typed, hub-damped; config precedence edges) ─► service/file hierarchy
              └─► Evidence-based score (cos + graph_ev + graph_sem [+ config propagation])
                    └─► Rerank top-30 with a local cross-encoder (experiment)  ─► ranked symbols + margin
                 │
                 ▼
         GATE 4-5: unresolved import/key in anchored region ─► request_evidence(name)
                   low margin & channels disagree ─► investigate further (more tool calls) or abstain
                 │
                 ▼
 CONTEXT: relationship-aware packing (symbol + caller/callee + key + value), compressed logs, budget
                 │
                 ▼
 DIAGNOSIS (LLM, read-only tools: read_symbol, search_code, graph_neighbours, config_readers)
   validated claims ─► target must be graph-reachable from evidence ─► else read more / abstain
                 │
                 ▼
 PATCH (SEARCH/REPLACE, scope = diagnosed target [+ its key/reader]) ─► policy (no tests, D31)
                 │
                 ▼
 VALIDATION (sandbox worktree): impacted tests first ─► reproducer + visible suite ─► ≤3 attempts with visible feedback
   ─► frozen patch ─► hidden suite once (never shown to a model)
                 │
                 ▼
 HUMAN APPROVAL bound to (patch sha256, base_sha, validation id); base drift ⇒ stale ⇒ revalidate
```

| Component | Decision |
|---|---|
| Code graph, corpus, content-hash embedding index, atomic manifests | **Retain** |
| Graph reassembly on every build | **Improve** → import-scoped patching |
| Evaluated hybrid (anchors + walks + hierarchy + linear score) | **Retain as the base**, then **improve** with config propagation and a reranker (dev-gated) |
| Product L/G arms in `investigate` | **Replace** with the hybrid, keeping L/G as a fallback flag. This is required by ADR 0004 §4.2 |
| Context packing | **Improve** (relationship units, log compression) |
| Diagnosis agent v5 | **Retain**, plus graph tools and the reachability check |
| Patch, scope, policy, sandbox, hidden gate | **Retain** |
| Test selection (P5-S15) | **Integrate** for early attempts |
| Approval | **Improve** (bind base_sha and the validation run; stale-on-drift) |
| Retrieval abstention rules | **Retain**, plus the evidence-completeness gate and margin-based confidence |

---

## 10. Ranked recommendations and roadmap

### 10.1 Ranked list

**Group 1: high impact, low complexity**

| # | Recommendation | Expected benefit | Evidence | Risks | Effort | Evaluation | Independent? | Arch. change? |
|---|---|---|---|---|---|---|---|---|
| 1 | Wire the evaluated hybrid into `investigate` (flagged, L/G fallback) | The system finally uses the retrieval A4 reports; ADR compliance | [Measured] +0.18–0.20 R@10 over BM25 on the same cases | Diagnosis prompts tuned for L/G context ordering | 1–2 d | Dev pipeline pilot (6 dev cases, ADR Stage B) | yes | small |
| 2 | Config-aware score propagation (key ↔ reader) | Targets 16 of 39 B misses and 7 of 27 A misses | [Measured] §2.2 pattern | Could demote code-symbol gold; tune on dev | 0.5 d | Dev R@10/MRR, offline over cached features (no re-indexing) | yes | no |
| 3 | Relationship-aware context packing plus log compression | Fewer tokens, the key, value and reader seen together | Repo-map practice [Opinion]; our miss pattern [Measured] | Budget contention | 1 d | Dev pipeline: tokens, diagnosis exact-target | yes | no |
| 4 | Approval bound to (patch, base_sha, validation id); stale on drift | Closes a safety gap | Design reasoning | None | 0.5 d | Unit tests | yes | no |
| 5 | Run the visible reproducer before diagnosis in the product (turns B into A) | Abstention recall in B 0.5 → about A's 0.88; fewer wasted LLM calls | [Measured] A vs B abstention gap | Not every real incident has a reproducer | 0.5 d (exists for A4) | Dev controls | yes | no |

**Group 2: high impact, architectural**

| # | Recommendation | Expected benefit | Evidence | Risks | Effort | Evaluation | Indep.? | Arch.? |
|---|---|---|---|---|---|---|---|---|
| 6 | Import-scoped incremental graph updates plus a reverse import index plus git-diff detection | Sub-second freshness; no full rebuilds | §3 analysis; Cursor practice [Vendor] | Subtle resolution bugs → test by equivalence: incremental graph must equal full rebuild on random edit sequences | 2–3 d | Property test (graph equality), timing | yes | yes (indexing) |
| 7 | Graph tools for the diagnosing agent (`graph_neighbours`, `config_readers`) plus a reachability check | Better exact-target diagnosis on indirect and config cases | LocAgent, CoSIL, OrcaLoca [Paper] | More calls; prompt changes | 1–2 d | Dev pipeline | yes | moderate |

**Group 3: experimental (dev-set evaluation first)**

| # | Recommendation | Expected benefit | Evidence | Risks | Effort | Evaluation |
|---|---|---|---|---|---|---|
| 8 | Local cross-encoder reranker on the top 30 (Qwen3-Reranker-0.6B or a jina reranker) | R@1/MRR; targets near misses | [Paper] general-code scores only | No transfer to incident→code; latency; dev only 16 cases, so overfitting risk | 1–2 d | Dev, paired CI; decision rule like the BM25 ablation |
| 9 | Swap the embedding model (jina-code-embeddings-0.5b, Qwen3-Embedding-0.6B) | Better anchors | [Vendor]/[Paper] MTEB-Code | Benchmark ≠ our task | 0.5 d plus re-embed | Dev |
| 10 | Evidence-completeness gate (unresolved import or key → request_evidence) | Missing-file abstention 0/3 → ? | Design reasoning | False positives on dynamic imports | 1 d | **Requires new dev missing-evidence cases first** |
| 11 | Margin and channel-agreement confidence for abstain or investigate-further | Calibrated abstention | [Paper] calibration literature | Small dev, so a noisy threshold | 0.5 d | Dev coverage and risk curve |
| 12 | Personalised PageRank from anchors instead of fixed-depth walks (adaptive depth) | Smoother long-range credit (indirect_dependency) | Aider [Opinion]; graph IR practice | Hub bias | 0.5 d | Dev, offline |
| 13 | Hypothesis-and-verify diagnosis step | Fewer wrong targets | [Paper, unverified detail] | +1–2 calls per case | 1 d | Dev pipeline |
| 14 | Multiple patch candidates plus test-based selection | Higher fix rate when the first patch fails | Agentless [Paper] | Token cost; RC1 shows first attempts already succeed | 1 d | Dev pipeline |

**Group 4: not worth the complexity now**

| Item | Reason |
|---|---|
| Multi-vector or late interaction (ColBERT) | 10–100× storage, no evidence for our task |
| Hosted vector DB or embedding APIs | No accuracy gain at our scale; cost and exposure |
| Tree-sitter, stack graphs, SCIP | Python-only scale; `ast` is milliseconds |
| HNSW or ANN indexes | Brute force is exact and fast below about 100k vectors |
| File watcher plus background daemon | Incident-time sync to a pinned commit is simpler and reproducible |
| LLM query expansion | Violates "local anchor discovery"; costs tokens per query |
| LLM context compression | Risk of dropping the decisive line |

### 10.2 Phased roadmap

| Phase | Content | Exit criterion |
|---|---|---|
| **1. Research and baseline** (this document) | Assessment, miss taxonomy, literature | Owner selects items |
| **2. Controlled dev experiments** | Items 2, 8, 9, 11, 12 run **offline over cached `hybrid_features` plus dev**, so re-indexing happens only for item 9. Read 15 dev misses by hand to confirm the §2 taxonomy. Because dev is small (16 ordinary cases), use leave-one-out or bootstrap on dev and pre-register each decision rule (same rule as the BM25 ablation). Build 3–6 **dev** missing-evidence cases before item 10 | Each item: keep or drop, by its pre-registered rule |
| **3. Select** | The owner approves the winning set; freeze the config | Signed decision record (ADR addendum) |
| **4. Implement and integrate** | Items 1, 3, 4, 5, 6, 7 and the approved experiments, behind flags; the equivalence test for the incremental graph | CI green; dev pipeline pilot runs end to end |
| **5. Retrieval benchmark** | Re-run the four-way comparison on v1.1 test **once** with the frozen config, the old hybrid as the baseline, and paired statistics | Report; no re-tuning afterwards |
| **6. Full pipeline benchmark** | Diagnosis, repair and abstention on the test split under the ADR 0004 budget (six BeatAPI keys) | Fix rate, exact target, tokens and latency vs the RC1 and L/G baseline |
| **7. Verification and documentation** | Reproduce from a clean clone; update the ADRs, ANALYSIS.md and the claims table | Sign-off |

---

## 11. Executive summary

1. **Best overall architecture.** Keep the evaluated hybrid as the core, and connect it to the agent (Alt 2 in §8):
   - semantic and evidence anchors, typed graph walks, the service/file hierarchy and the linear evidence score;
   - plus config-aware propagation and (if dev confirms) a small **local** reranker on the top 30;
   - plus relationship-aware context;
   - plus graph tools for the read-only diagnosing agent;
   - with the existing scoped patching, sandbox, hidden gate and hash-bound approval.

   Everything stays local; no new API or infrastructure costs.
2. **Highest-impact improvements.**
   - Wire the hybrid into `investigate`. Today the agent still uses the older BM25/graph arm.
   - Fix config-key under-ranking (46% of B misses).
   - Rerank the head of the list: 53 of 66 misses are ranking errors with the gold already in the pool, and 0 are caused by hierarchical pruning.
3. **Best incremental-indexing strategy.**
   - git diff (with rename detection) as the change detector.
   - Re-parse only changed files; patch the graph for those files plus their importers via a reverse import index.
   - Re-embed only unseen content hashes. This already exists: a 0.03 s warm sync, with moves reusing vectors.
   - Publish per-commit snapshots with the existing atomic manifest swap, so queries never see a half-built index.
   - Prove correctness with an incremental-equals-full-rebuild property test.
4. **Reducing latency and indexing cost.** Retrieval is already under 1% of case time (about 0.3 s per query). Keep brute-force vectors and networkx. Add per-snapshot walk and query caches and a resident embedding model. The real latency and cost lever is fewer and better LLM calls: graph tools instead of blind reads, compressed logs, and relationship-aware packing.
5. **Best diagnosis and patch improvements.**
   - Graph navigation tools for the agent (LocAgent and CoSIL-style evidence).
   - A target-must-be-reachable-from-evidence check.
   - Reproduce-first gating (it turns B-type incidents into A-type).
   - Impact-based test selection for early attempts.
   - Approval bound to the base commit and validation run.
   - Multi-candidate patching only if dev shows wrong-patch failures.
6. **Test first, all on dev, offline, at zero API cost.**
   - Config-aware propagation (item 2).
   - Local reranker (item 8).
   - Embedding model swap (item 9).
   - Then a 6-case dev pipeline pilot of hybrid-in-`investigate` (item 1) together with relationship-aware packing (item 3).
7. **Implementation risks.**
   - **Overfitting the 16-case dev split.** Mitigate with pre-registered rules, bootstrap, and expanding dev.
   - **Transfer gap.** Reranker and embedding benchmark gains may not transfer to incident→code queries.
   - **Incremental graph resolution bugs.** Mitigate with the equivalence test.
   - **Prompt and context changes shifting diagnosis behaviour.** Mitigate with the dev pilot before the test run.
   - **Missing-file detection needs new dev cases** before it can be evaluated honestly.
   - **Every claim here about external systems** is labelled by evidence type; none was reproduced in this repository.

---

## Sources

Retrieved 5 Dec 2026. Dates are publication dates where known.

**Papers**
- Agentless, Xia et al., arXiv 2407.01489 (Jul 2024): https://arxiv.org/abs/2407.01489v1 ; GitHub https://github.com/liunix61/Agentless
- LocAgent, Chen et al., ACL 2025: https://aclanthology.org/2025.acl-long.426 ; https://arxiv.org/abs/2503.09089v2
- CoSIL, arXiv 2503.22424 (ASE 2025): https://arxiv.org/abs/2503.22424v2
- OrcaLoca, arXiv 2502.00350 (2025): https://arxiv.org/abs/2502.00350v2
- Hierarchical localization (BugCerberus), arXiv 2502.15292 (2025): https://arxiv.org/html/2502.15292v1
- CoIR benchmark, arXiv 2407.02883 (2024; ACL 2025): https://arxiv.org/abs/2407.02883v1
- Qwen3 Embedding and reranking, arXiv 2506.05176 (Jun 2025): https://arxiv.org/abs/2506.05176
- Code search reranking benchmark (COREB), arXiv 2605.04615 (2026): https://arxiv.org/pdf/2605.04615
- CodeXEmbed, arXiv 2411.12644: https://arxiv.org/html/2411.12644v3
- TestPrune (regression tests in issue resolution), arXiv 2510.18270 (Oct 2025): https://arxiv.org/abs/2510.18270
- Contribution of test signals, arXiv 2604.07789 (Apr 2026): https://arxiv.org/html/2604.07789v1
- PatchPilot, arXiv 2502.02747: https://arxiv.org/html/2502.02747v2
- Abstain and Validate (Google), arXiv 2510.03217 (Oct 2025): https://arxiv.org/abs/2510.03217v1 ; https://research.google/pubs/abstain-and-validate-a-dual-llm-policy-for-reducing-noise-in-agentic-program-repair/
- Calibration for code revision, arXiv 2604.06723 (Apr 2026): https://arxiv.org/html/2604.06723
- Localized calibrated uncertainty in code LMs, arXiv 2512.24560 (Dec 2025): https://arxiv.org/html/2512.24560v1
- ripgrep-driven localization, arXiv 2601.23254 (2026, preliminary): https://arxiv.org/pdf/2601.23254
- Stack graphs (GitHub), arXiv 2211.01224 (2022): https://www.arxiv.org/pdf/2211.01224

**Vendor and engineering posts**
- Cursor, "Securely indexing large codebases" (27 Jan 2026): https://cursor.com/blog/secure-codebase-indexing
- Sourcegraph, SCIP announcement: https://sourcegraph.com/blog/announcing-scip ; https://github.com/sourcegraph/scip
- Jina, jina-code-embeddings-0.5b: https://jina.ai/en-US/models/jina-code-embeddings-0.5b/
- Aider repo map (DeepWiki summary): https://deepwiki.com/Aider-AI/aider/4.1-repository-mapping
- Continue.dev, accuracy limits of codebase retrieval: https://blog.continue.dev/accuracy-limits-of-codebase-retrieval
- JetBrains AI blog, RAG for semantic code search (Sep 2026): https://blog.jetbrains.com/ai/2026/09/building-a-rag-pipeline-for-semantic-code-search-a-developer-diary-and-field-notes/
- Qodo, RAG for 10k repos: https://www.qodo.ai/blog/rag-for-large-scale-code-repos/
- Zilliz (vector-DB vendor), against grep-only retrieval: https://zilliz.com/blog/why-im-against-claude-codes-grep-only-retrieval-it-just-burns-too-many-tokens
- SQLite vector search state (vendor benchmark): https://marcobambini.substack.com/p/the-state-of-vector-search-in-sqlite

**Engineer opinions and secondary accounts**
- Why coding agents don't use RAG (Claude Code account, secondary): https://labuladong.online/en/interview/agent/coding-agent-rag/
- Code retrieval: grep, RAG, or both? (Medium): https://medium.com/@jhanavibehl/code-retrieval-grep-rag-or-both-706cdefd0b70
- Codebase RAG vs grep, 40-question test (ITNEXT): https://itnext.io/codebase-rag-vs-grep-for-ai-coding-agents-the-same-grep-hits-scored-10-30-or-34-of-40-5f8738c2e766
- "Is RAG dead?" (akitaonrails, Apr 2026): https://akitaonrails.com/en/2026/04/06/rag-is-dead-long-context/

**Internal (measured)**
- `results/a4_retrieval/ANALYSIS.md` and `results/a4_retrieval/v1.1/{summary.json, hybrid_*.json, hybrid_features/}`
- `docs/research/final-evaluation-report.md`, `experiment-performance.md`, `incremental-index-measurements.md`, `graph-performance.md`
- `docs/adrs/0004-a4-evaluation-design.md`
