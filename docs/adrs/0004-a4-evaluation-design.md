# ADR 0004 — A4 evaluation design: new benchmark, four retrieval methods, separate 2×2

**Status:** PROPOSED (2 December 2026). Owner decisions recorded 2 Dec 2026: the 120-case composition (§3.1) and the four-way retrieval comparison on the same 100 cases are approved, subject to quality and reproducibility; the team has three members (Ruhan, Rafique, Taha). **Later owner decision, 2 Dec 2026:** Claude is the independent case reviewer and evaluator; Ruhan oversees, reviews Claude's reports and signs off (§3.7, §7). Still needed: owner approval of the remaining open items (§8), and **supervisor agreement** for the retrieval-architecture change (A4 §2: "Significant changes must be agreed with the supervisor"). The final architecture must not be described as supervisor-approved until his written reply is on file.
**Supersedes when accepted:** `docs/research/a4-claims.md` §4 (the 65-case G1 subset) and the "≥50 held-out labelled examples" line in `docs/domain/traceforge/index.md`.
**Does not change:** scope (config + application code in a Docker lab; infrastructure read-only), the single tool-calling agent, hash-bound human approval, hidden-test isolation, the GLM-5.3-Flash model choice, USD 0 budget.

Evidence labels: **FACT** (read in a cited file), **INFERENCE** (my reasoning), **UNKNOWN** (not verified).

---

## 1. Context

### 1.1 What the sources require (FACT)
| Source | Exact wording (abridged only where marked …) |
|---|---|
| Supervisor email, 18 Nov 2026 ¶6 | "Prepare at least 50 labelled evaluation examples for each implemented AI component, with different failure causes, realistic variations, and appropriate baseline comparisons." (stated for "the Assignment 3 evaluation requirements") |
| Supervisor email ¶5 | "Include a comparison that isolates the effects of graph retrieval and iterative test feedback so that improvements can be attributed to specific components." |
| A4 statement §4 | "Evaluation datasets: a held-out, labelled test set for each main AI component, normally at least 100 examples, including difficult and edge cases. Smaller sets must be justified." |
| A4 statement §4 | "Comparison of alternatives: at least two alternatives compared for the main AI tasks, for example different models, prompting against fine-tuning, or retrieval configurations, with the final choice justified by the results." |
| A4 statement §5 (R&D) | "Results must come from repeated runs (for example three or more seeds or data splits), reported as mean and standard deviation, with a significance test where differences are small." |
| A4 rubric D1 (3 marks) | "Held-out, labelled test set for each main AI component, normally at least 100 examples, including difficult and edge cases; smaller sets justified" |
| A4 statement §4 Table 2 | Lists component *types*: "Retrieval (RAG): Recall@K, MRR, nDCG"; "Agents and tool calling: task success rate, correct tool selection, tool-call success rate, steps per task"; "Every AI component: latency (median and 95th percentile), cost per request, failure and fallback rate" |
| Domain index | AI components are 1. Retrieval, 2. Diagnosis (LLM), 3. Repair (LLM); the report is a deterministic template, not an AI component |

### 1.2 What "main AI component" means
- **FACT:** A4 does not define "main AI component".
- **INFERENCE (from the wording):** a component is a functional part of the product, typed by Table 2 (retrieval, agent/tool calling, …). "Retrieval configurations" are named as *alternatives* compared for a main AI task. So BM25, Graph, Semantic and the final architecture are **four alternatives of one component (Retrieval)**, not four components.
- **Consequence:** the ≥100 rule binds each **component's held-out test set**: Retrieval, Diagnosis and Repair each need ≥100 labelled held-out examples. A4 does not literally require every alternative to be scored on ≥100, but:
  1. D3 requires the final choice to be "justified by the results", which needs a paired comparison on the same cases;
  2. a 50-case baseline set would itself be a "smaller set" that "must be justified";
  3. BM25, Graph and Semantic retrieval run locally with no API cost, so scoring them on all 100 costs minutes, not quota.
  **Decision: all four retrieval methods are scored on the same 100 cases.** This applies the owner's rule "if the requirement means … increase those to 100 each" and the fairness rule "use the same cases across methods wherever possible".

### 1.3 Why the frozen A3 test split is not enough (FACT, from `a4-claims.md` §1 and the 2 Dec audit)
- 151 cases, but they are variants of **35 fault sites**; the independent n is 35.
- All sites were written by one author's session; the 25 % second-author / blind-review safeguard (D28) was not done.
- Identifiers are descriptive and symptoms expose the faulty function's name via visible test names, which biases toward lexical retrieval (`final-evaluation-report.md` §10).
- Repair is saturated: every staged-evaluation patch passed on attempt 1, so feedback (the F factor of the 2×2) was never exercised.
The A3 split stays frozen and is reported as prior evidence (A3 continuity, C1–C4 in `a4-claims.md`). It is **not** counted toward the new A4 sets.

---

## 2. Decision summary

| Item | Value |
|---|---|
| New benchmark | **TF-A4-v1: 120 unique cases** = 100 *localizable* cases (gold file + symbol; repairable) + 20 *non-repairable control* cases (10 `runtime_dependency`, read-only infrastructure; 10 `insufficient_evidence`, correct answer is to abstain) |
| Retrieval component (held-out n) | 100 localizable cases (retrieval metrics need a gold location); the 20 controls are added for the final architecture's abstention metrics only |
| Diagnosis component (held-out n) | 120 cases (all four outcome classes) |
| Repair component (held-out n) | 100 localizable cases |
| Retrieval Stage A (independent baselines) | BM25 × 100, Graph × 100, Semantic × 100 = **300 measurements** |
| Retrieval Stage B (final architecture) | Hierarchical + Graph-Guided Retrieval with Semantic Anchor Discovery × 100 (+20 controls) = **100 measurements (+20 abstention measurements)** |
| Supplementary arm (labelled as such) | Current product G arm (BM25 + graph features) × 100, reported separately as a hybrid, never as "Graph" |
| 2×2 (supervisor ¶5), separate experiment | L0/G0/L1/G1 × 120 cases = **480 case-runs** (repair attempted only on the 100 localizable) |
| Code-only external set | 14 validated BugsInPy FastAPI bugs, reported separately (supervisor ¶7: code-only benchmarks do not validate config/infra) |
| Independent case review and evaluation execution | **Claude** (AI reviewer, separate from the builders; §3.7, §7) |
| Oversight, review of Claude's reports, freeze approval, experiment sign-off, final submission | **Ruhan** |

### 2.1 Independent ≥100 coverage per component (checked against A4 §4 wording)
The same 120 cases serve all three components, but **each component has its own label and its own scoring**, so one component's labels never stand in for another's. A4 asks for "a held-out, labelled test set for each main AI component"; sharing cases across components does not conflict with that wording, as long as each set is labelled for its own task and held out from tuning.

| Component | Cases | Label used (from the fault injection, verified by the independent reviewer, Claude; never from the evaluated model) | Scored on |
|---|---|---|---|
| Retrieval | 100 known-fault | gold file(s) + gold symbol(s) + dependency path | ranked list vs gold (§4.3) |
| Diagnosis | 120 (100 known-fault + 20 controls) | outcome class + exact target (file/symbol/config key) + causal explanation; for interacting faults, one entry per fault and a marked *primary* fault (the one the reproducer exposes) | class accuracy, macro-F1 over 4 classes, exact-target rate, abstention precision/recall |
| Repair | 100 known-fault | the **test oracle**: predefined failing reproducer + hidden regressions + relevant existing tests (the gold patch is a reference that proves the case is repairable; any patch that passes the oracle and the policy checks counts) | verified repair rate, attempts used |

**Conditions that keep Repair at ≥100 (admission rules, §3.2):** every known-fault case must be repairable *within the product's own patch policy* (≤60 changed lines, ≤2 files, no test edits). A "multi-file root cause" means the causal chain crosses files; the gold fix still touches ≤2 files. A case whose fix needs more is rejected or the policy change goes through its own ADR. With exactly 100 known-fault cases there is no margin: one rejection drops Repair below 100. **Build ~110 known-fault candidates** and freeze the first 100 (stratified) that pass review.

**Held-out means no tuning on these cases.** The final architecture's thresholds (abstention, traversal limits, weights) are fixed on a separate dev set. **DECIDED (owner, 2 Dec 2026):** a separate **20-case dev set (TF-A4-dev)** built the same way, using mechanisms not reused in the 120. It is used only for architecture tuning, debugging, parameter selection and the pilot. Its results are never reported as evaluation results, and evaluation-set results are never used to tune anything.

---

## 3. Dataset plan (TF-A4-v1)

### 3.1 Composition
| Block | Cases | Outcome class | Purpose |
|---|---|---|---|
| L-code | 50 | `application_code` | retrieval, diagnosis, repair |
| L-config | 40 | `configuration` (precedence, env vars, Compose, wrong consumer) | retrieval, diagnosis, repair |
| L-mixed | 10 | multiple interacting faults (code + config, or two files) | retrieval (all gold locations), diagnosis, repair |
| C-runtime | 10 | `runtime_dependency` (read-only infra evidence; no patch) | diagnosis, abstention-from-patching |
| C-abstain | 10 | `insufficient_evidence` | diagnosis, abstention precision/recall |
| **Total (frozen evaluation set)** | **120** | | |
| *Build target* | ~110 known-fault candidates + 20 controls | | owner decision 2 Dec 2026: the first 100 known-fault cases (stratified to the quotas above) that pass Claude's independent review are frozen; the quality threshold is never lowered to reach the count |
| *Separate dev set* | 20 (TF-A4-dev) | mixed | tuning, debugging and pilot only; never reported, never merged into the 120 |

Quotas are minimums for the build; the frozen counts are what get reported.

### 3.2 Every case is complex (build rule)
A case is admitted only if it carries **at least two** challenge tags from §3.3 and is **not** any of: a single-line bug in the function named by the failing test; a superficial variant of another case; a root cause another case already uses. **Uniqueness key:** `(service, file, symbol, fault mechanism)` must be unique across all 120; a fault *mechanism* (for example "off-by-one in retry boundary") may appear at most twice, in different services.

### 3.3 Challenge coverage (minimum number of cases carrying each tag)
| Tag | Min | Tag | Min |
|---|---|---|---|
| Vocabulary mismatch / short or abbreviated identifiers | 25 | Strong exact-identifier overlap (fairness counterweight) | 25 |
| Hidden multi-file root cause | 30 | Indirect dependency (≥2 hops from symptom to cause) | 25 |
| Misleading or outdated comment / docstring | 15 | Decoy function (near-duplicate name, not on the failure path) | 15 |
| Config precedence / env var / Compose override / wrong consumer | 30 | Shared utility used by several callers | 15 |
| Graph relationship that leads *to* the cause | 20 | Graph relationship that *misleads* (hub, cycle, wrong neighbour) | 15 |
| Unresolved dynamic relationship (getattr, registry, DI) | 10 | Test link that points at the cause / away from it | 10 each |
| Similar symptom, different cause (paired cases) | 10 pairs | Ambiguous clue / mixed evidence | 15 |
| State, boundary or async fault (reproducible only) | 15 | Multiple interacting faults | 10 (= L-mixed) |
| Strong semantic similarity, different wording | 15 | Misleading semantic similarity | 10 |
| Insufficient evidence, abstention correct | 10 (= C-abstain) | | |
| Generic or misleading error message (where realistic) | 15 | Clues that need a **combination** (lexical + structural, or semantic + structural) | 20 |

A **design matrix** (`datasets/tf-a4/design_matrix.csv`, one row per case, one column per tag) is committed with the dataset; coverage is checked by script, not by eye.

### 3.4 Fairness controls (no method is favoured by construction)
- Before any method runs, compute and freeze per case: **lexical overlap** (share of gold-symbol sub-tokens present in the incident text), **graph distance** from the nearest evidence anchor to the gold symbol (computed with `codeintel`, not estimated), and **semantic similarity** (embedding cosine between incident text and gold chunk). Target: each of the three is roughly balanced between low and high halves across the 100 localizable cases. Report the distribution.
- No gold symbol name, file path, test ID that names the gold symbol, or patch text appears in the incident text, logs or visible test list (leak scan by script).
- **Repository diversity (simplified, owner-approved 2 Dec 2026):** 3 services: `shop_api`, `worker` and **1 new lab service**, with no service contributing more than half the cases. Statistics are clustered by service. The smaller number of services is reported as a limitation.
- **Per-case retrieval-bias audit (Claude, during acceptance, §3.7).** Every case gets the three computed scores above plus the reviewer's written judgement, with a justification citing the specific clue, of which method its incident text, logs, identifiers and clues favour: `lexical`, `semantic`, `structural`, `combination` or `none` (generic/misleading). Balance targets across the 100 fault cases: at least 15 each for `lexical`, `semantic` and `structural`, at least 20 `combination`, at least 10 `none`. Imbalance found before the freeze goes back to the builders as a rebalancing request. After the freeze nothing changes; the distribution is reported as measured.
- Audits committed with the freeze: duplicate root causes, repeated mechanisms, repeated clue phrasing (n-gram overlap between incident texts), gold-symbol leakage, near-identical repository structures.

### 3.5 Per-case record (extends the existing `CaseManifest` contract additively)
Unique ID; repository snapshot SHA; service; incident text; logs; stack trace (if any); reproduction steps; Docker / Compose config; outcome class; gold file(s); gold symbol(s); causal explanation; dependency path (anchor → … → cause); expected diagnosis or abstention; expected repair behaviour; gold patch; predefined failing reproducer and expected repaired result; hidden regression tests; challenge tags; difficulty; label provenance; reviewer status.

**Where hidden material lives:** gold patch, gold labels, reviewer notes and hidden tests stay under `datasets/hidden_tests/` and the hidden manifest, which the model-visible path never reads (existing leak guard, `security.md` "Hidden acceptance tests never enter the model's context").

### 3.6 Ground truth: how the actual root cause is established
1. Start from a service whose full suite passes (3× in the sandbox).
2. Inject a documented fault (the injection *is* the gold label; it never comes from agent or evaluated-model output, `ml.md`).
3. Reproduce: the reproducer is red on the faulty tree and green on the gold-fixed tree, 3× each, no flakes.
4. Run hidden regressions and unrelated existing tests on the gold-fixed tree: all green.
5. Multi-file causes: every gold location is listed; a case counts as localized at k only if **all** gold files appear in the top k (strict) — "any gold file" is reported as a secondary metric.
6. Similar-symptom pairs: two cases share a symptom family but have different gold causes; both must be in the same split.
7. Abstention cases: the evidence is constructed so that no gold location is derivable; the label is `insufficient_evidence` and the correct output is "no patch".

### 3.7 Build, independent acceptance and freeze (owner rules, 2 Dec 2026)
**Builders:** Rafique and Taha (split in §7.1). They construct the cases and correct the rejected ones. A builder never accepts their own case.

**Independent reviewer: Claude** (Anthropic's model, run as Claude Code on the review machine; the model ID is recorded on every review row). Claude reviews **every final evaluation case** and records ACCEPT, REJECT or BLOCKED. Ruhan does no case-by-case review (owner decision, 2 Dec 2026).

**Per-case procedure.** The reviewer executes every step itself. Builder assertions, manifest fields, test outputs and pasted evidence are never taken as results.
1. **Reproduce** the original failure from a clean environment: fresh checkout of the case snapshot SHA, fresh sandbox, reproducer red 3×.
2. **Root cause:** read the injected change against the clean snapshot and trace the failing path from the reproducer to it. The error message alone never counts.
3. **Gold file(s) and symbol(s):** each exists at the snapshot and lies on the traced path (or is the config key consumed there). For multi-file causes, the list is complete.
4. **Diagnosis and abstention label:** the outcome class and exact target follow from the evidence. `insufficient_evidence` controls: no gold location is derivable from the model-visible inputs. `runtime_dependency` controls: the cause is outside the patchable scope.
5. **Repair:** apply the gold patch to a fresh tree; reproducer green 3×; the patch meets the policy (≤60 lines, ≤2 files, no test edits).
6. **Regression:** predefined tests and hidden regression tests green on the gold-fixed tree; unrelated existing tests green too.
7. **Leakage:** a script scan of every model-visible input (incident text, logs, stack traces, visible tests and test names, comments, docstrings, repository snapshot) for gold file/symbol names, gold-patch lines, hidden-test content and reviewer notes, then read by the reviewer.
8. **Retrieval-bias audit (§3.4):** the three computed scores, plus a label (`lexical`, `semantic`, `structural`, `combination`, `none`) and a justification naming the clue.
9. **Decision:**
   - **ACCEPT** only if every applicable step is PASS and the admission rules hold (§3.2: uniqueness, ≥2 challenge tags, patch policy).
   - **REJECT** if any step fails or an admission rule is broken. The case returns to its builder with the failing step and the evidence.
   - **BLOCKED** if a step could not be executed (missing tooling, Docker failure, unavailable snapshot, or evidence the reviewer cannot resolve). A BLOCKED case is never accepted.
   - A corrected or unblocked case is reviewed again **from step 1** as a new attempt. Earlier attempts stay in the log.

**Tools.** `task case:verify CASE=<id>` (builders' tool, WP16) is one input, not proof. The reviewer also runs reproduction, patch application and the tests directly, through the project's sandbox runner and git, and compares the two. A disagreement is a REJECT, or BLOCKED if the tool is at fault. Helper scripts the reviewer writes are saved with the evidence; they are not benchmark code.

**Review record:** `datasets/tf-a4/review_log.csv` (header committed 2 Dec 2026). One row per review attempt; rows are appended, never edited. Columns:
- `case_id`, `attempt`, `review_date_utc`, `builder`, `build_assistant`, `reviewer`, `case_snapshot_sha`, `manifest_sha256`;
- `reproduction`, `root_cause`, `gold_location`, `diagnosis_label`, `repair_validation`, `regression_predefined`, `regression_hidden`, `leakage_audit`: each `PASS`, `FAIL`, `BLOCKED` or `N/A` (N/A with a reason, e.g. repair for controls);
- `bias_label`, `bias_justification`, `lexical_overlap`, `graph_distance`, `semantic_similarity`;
- `status` (`ACCEPT`, `REJECT`, `BLOCKED`), `evidence_ref`, `rejection_reason`, `correction_history` (what the builder changed since the previous attempt).

**Evidence:** `datasets/tf-a4/review/<case_id>/attempt-<n>/`: commands run, raw outputs (long logs trimmed to the relevant lines, with the full log's sha256), leak-scan output, bias scores and the decision note. It is treated like hidden material: the model-visible path never reads it. WP16 adds the folder to the leak guard's forbidden roots, and Claude checks this with a planted canary during the pilot.

**Attribution:**
- The `reviewer` column reads `Claude (<model id>)`. A review is never attributed to a team member.
- Review records are committed from the review machine, so git shows Ruhan's identity as author. The commit subject names the reviewer (`review(tf-a4): Claude review, batch <n>`), and the `reviewer` column is authoritative.

**Authority:**
- Claude decides each case. Nobody turns a REJECT or BLOCKED into an ACCEPT; the only route is correction and a fresh review from step 1.
- No case is accepted because of deadline pressure. A quota shortfall is reported; the freeze then slips, or the deficit is disclosed (owner decision at that time).
- **Ruhan keeps final authority over the dataset as a whole.** He approves or rejects the freeze on Claude's acceptance report, can send any accepted case back for re-review, and can withhold project sign-off if the evidence is inadequate.

**Review throughput (INFERENCE; measured on TF-A4-dev before the first final batch):**
- About 10–15 min wall clock per final case, mostly sandbox runs (3 red + 3 green + hidden + suite, 30 s–2 min each).
- With 3 sandboxes in parallel: about 4–5 min per case, so about 10–12 h for about 140 attempts (120 cases plus about 15 % resubmissions).
- Batches are reviewed as they arrive, not after all 120. If the dev-set measurement exceeds 15 min per case, the schedule is re-planned at once.

**Operational dependency (FACT about how Claude runs):**
- Claude acts only inside a session on the review machine (Ruhan's: Docker, repository, dataset).
- That machine must stay on from 3 Dec 18:00 to submission, and a session must be started for each batch ("review batch <n>").
- Starting a session is operation, not review: whoever starts it gives no verdict.

**Limits of an AI reviewer (disclosed in the paper and in the AI tool declaration):**
- **Shared model family:** if a builder used Claude to write a case, reviewer and author share a model family. Each manifest records the builder's assistant (`build_assistant`); the review session never sees builder conversations; results are split by `build_assistant` where n allows. Reported as a threat to validity.
- **Shared code history:** Claude-assisted sessions also wrote parts of the product (e.g. the worker pool, `5ccd811`), so the evaluator is not fully independent of the implementation. Scoring uses fixed, pre-declared rules (§4.3, §4.5) and is regenerable by script.
- **Separate from the evaluated model:** Claude is not GLM-5.3-Flash, and the evaluated model never writes, sees or labels cases.

**TF-A4-dev:** lighter review by Claude (steps 1, 5, 7), because dev cases are never reported.

**Freeze:**
- Claude proposes the freeze with an acceptance report: counts per quota, challenge-tag coverage, bias distribution, and the rejected/blocked list with reasons. **Ruhan approves or rejects it.**
- `datasets/manifests/tf-a4-v1.json` + `tf-a4-v1.sha256`; the runner's freeze guard refuses any other hash.
- Post-freeze corrections are versioned (`tf-a4-v1.1`), logged with a reason, re-reviewed from step 1, and applied to every method and condition.

**Author-bias statement:** cases are written with AI coding assistance; the evaluated model (GLM-5.3-Flash) never writes, sees or labels them. Reported as a threat to validity.

### 3.8 Development stages (owner rule, 2 Dec 2026)
Complex evaluation cases are never used to develop or debug components.

| Stage | Cases | Used for | Never |
|---|---|---|---|
| **Dev Stage A: tiny cases** | Existing A3 dev cases, no construction needed: `shop_api-002` (simple code fault), `shop_api-017` (simple config fault), `shop_api-011` (small dependency: the quote path), `shop_api-004` (abstention), plus `shop_api-003` (runtime outage) only if needed. More tiny cases only to reproduce a specific bug | Debugging, output checks, integration of each component and of the worker pool | Reported as evaluation evidence |
| **Dev Stage B: pilot** | 6 of the 20 TF-A4-dev cases | The whole architecture and runner end to end: Semantic Anchor Discovery, hierarchy, Graph ON/OFF, feedback ON/OFF, ranking, diagnosis/abstention, repair validation, parallel execution, checkpoint/resume. All fixes happen here, before the freeze | Reported as evaluation evidence |
| **Dev Stage C: final held-out evaluation** | TF-A4-v1 (120), frozen | Only after the code freeze, Claude's acceptance of every case and Ruhan's approval of the freeze. Prompts, weights, thresholds and parameters are never changed in response to its results | Tuning. Any post-freeze code change is versioned, and every affected condition is re-run and disclosed |

## 4. Retrieval experiment

### 4.0 This experiment repeats and corrects the A3 retrieval comparison (owner requirement, 2 Dec 2026)
**What A3 reported (preserved as historical results, not re-labelled):**
- BM25 vs BM25+graph on pipeline evidence, n = 127 cases from 35 fault sites: Recall@5 0.209 vs 0.402 (+0.193, clustered 95 % CI [+0.083, +0.321]); Recall@10 difference not significant (+0.031, CI includes 0) (`a4-claims.md` C1).
- Embedding-based semantic retrieval (P5-S08, preregistered, dev split n = 31): NO-GO. Dense MRR 0.384 vs BM25 0.746 on exact-identifier queries; dense or hybrid were nominally ahead only on paraphrased/identifier-free queries (n = 6 each, CI includes 0) (`embedding-hybrid-evaluation.md`).
- Fixture-repo benchmark: BM25 and graph rankings were byte-identical by construction, because the queries had no anchors (`retrieval-benchmark-baselines.md`).

**Why those conclusions may be biased toward BM25 (FACT and INFERENCE, labelled in the cited files):**
- Every lab identifier was descriptive.
- Symptoms exposed the faulty function's name through visible test names (`final-evaluation-report.md` §10).
- Gold names appeared verbatim or partly in the symptom text for ~94 % of cases (coarse proxy, 2 Dec audit).
- Labels were written by one AI-assisted session with no second-person review.
- The independent n was 35 fault sites, not 151 cases.
- A3's "graph" arm was a **BM25 + graph hybrid**, so A3 never measured an independent graph method.

**What A4 does differently:**
1. All four methods (BM25, Semantic, independent pure Graph, final architecture) run on the **same 100 independently accepted fault cases**, with identical inputs, candidate universe and k.
2. The dataset is designed not to favour any method (§3.3, §3.4): lexical, semantic, structural and combination clues, plus generic/misleading error messages.
3. Every case is bias-audited (§3.4), and results are reported **per bias stratum**.
4. The paper presents A3 and A4 side by side, states the dataset differences and explains why A3's BM25 advantage may reflect dataset construction rather than retrieval quality.

**Ownership (owner decision, 2 Dec 2026):**
- **Claude owns and executes this experiment** as the independent evaluator. It is a research experiment, not a manifest check.
- Claude runs all four methods on the 100 accepted fault cases (plus the 20 controls for the final architecture), inspects every per-case result, does the bias analysis, the stratified tables, the paired statistics and the A3-vs-A4 comparison, and writes the evidence-backed results report.
- Rafique and Taha implement the methods and build the dataset. They never accept their own cases or score their own system.
- Ruhan reviews Claude's report and gives or withholds the experiment sign-off.
- No method is removed and no part of the experiment is shortened to save time.

### 4.1 Methods (all receive identical incident evidence, repository snapshot, candidate universe, output limit k=10, and scoring)
| Method | Definition | Must not use |
|---|---|---|
| **BM25** | Existing `rank_bm25.BM25Okapi` over function-level chunks; identifier-aware tokenizer (snake/camel split); documented tie-break (stable by path, then line) | graph, embeddings |
| **Graph** | **Pure graph ranker, new**: anchors from evidence only (trace frames, config keys, routes, failing-test names) → bounded traversal (≤3 hops, hub cap) over imports/calls/config/test edges → rank by path distance, edge-type weights and anchor count | BM25 scores. (The current `rank(…,"G")` adds graph features *on top of* BM25, so it is the supplementary hybrid, not this method.) |
| **Semantic** | Embedding retrieval: local Ollama embedding model (model + digest pinned in the run record, candidates already measured in `retrieval_next/`), function-level chunks, cosine similarity, exact search (no ANN needed at this size) | BM25, graph |
| **Final architecture** | Hierarchical + Graph-Guided Retrieval with Semantic Anchor Discovery (§4.2) | — |
| Supplementary: hybrid | current product G arm (BM25 + graph features) | reported only as "hybrid", never as Graph |

#### 4.1a Retrieval evidence: fixed two-condition ablation (owner decision, 4 Dec 2026; supersedes "identical incident evidence" above)
Every method (BM25-only, embedding-only, graph-only, final hybrid) is run under **both** conditions on the same cases, corpus snapshot, k=10 and scorer; results are reported side by side, never pooled.

| Condition | Query text | Excluded |
|---|---|---|
| **A** (with test output) | incident + logs + stack trace + failing-test output (failing test ids, assertion line, produced vs expected values) captured once by `agent.symptom.collect_symptom` on the faulty tree (visible reproducer + visible suite) | gold, patches, hidden tests, reproducer source, reviewer notes |
| **B** (without test output) | incident + logs | everything in A's extra column: stack trace, failing-test names, tracebacks, assertion details |

Fairness: one frozen query file per condition (`datasets/tf-a4/retrieval/queries_A.jsonl`, `queries_B.jsonl`, built by `scripts/tfa4_retrieval_inputs.py` through `retrieval_bench.a4_gold.condition_query`); every method reads only that file. No method may run its own tests or read other case fields. Gold resolution is `a4_gold.resolve_gold` (corrections log `datasets/tf-a4/corrections_2026-12-04.md`). No TF-A4 log contains a traceback or file path (checked 4 Dec), so B is free of location hints except what the incident wording carries. The A−B difference per method is reported with a paired test (§5.1).

### 4.2 Final architecture: what must be specified before the freeze
**Pipeline (owner decision, 2 Dec 2026):** Semantic Anchor Discovery → Hierarchical Retrieval → **Graph-Guided Retrieval** → Evidence-Based Ranking → Diagnosis / Abstention. Graph-Guided Retrieval is a **core, always-on component** of the shipped architecture, not an optional enhancement. The only configuration with graph traversal disabled is the "Graph OFF" ablation arm of the 2×2 (§6.1). It is never shipped and never reported as the final architecture.

Semantic Anchor Discovery is **not** embedding retrieval: it maps incident evidence to candidate *anchors* (symbols, config keys, routes) that the graph then explores. Before any Stage B run, the implementers (Rafique, Taha) write down: (1) how anchors are discovered (deterministic extraction, local embeddings over identifier names, or an LLM call; an LLM call costs one request per case and is counted in tokens and latency); (2) the hierarchical narrowing (repository → service → module → file → class → function) and its pruning rule; (3) traversal limits; (4) ranking criteria; (5) the abstention rule and its threshold, fixed on the dev split, not on the frozen set; (6) how unresolved dynamic edges are reported. It runs in the real `investigate` path, not as a side module.

### 4.3 Scoring rules (fixed before execution)
- Unit of ranking: function/method (config keys count as symbols); file-level metrics are derived from the symbol list.
- Metrics: Recall@1/5/10 (strict all-gold and any-gold), MRR (first gold), nDCG@10 (binary relevance, all gold), gold-file accuracy@1, gold-symbol accuracy@1, root-cause localization (all gold symbols in top 10), evidence coverage (share of gold dependency-path nodes in the returned evidence).
- Ties: broken by the documented rule; a method that cannot break ties is scored at the **pessimistic** rank of the tie group.
- Fewer than k results: missing ranks count as misses; no padding.
- Abstention (final architecture only): precision and recall of "abstain" against the 10 `insufficient_evidence` controls plus any localizable case where it abstains (counted as a miss for retrieval metrics).
- Cost: latency per query (p50/p95), index build time, peak memory, tokens (final architecture only, if it calls a model).

### 4.4 Measurement count (unique cases vs method evaluations)
| | Unique cases | Method evaluations |
|---|---|---|
| Stage A | 100 | 300 (BM25 100, Graph 100, Semantic 100) |
| Stage B | 100 (+20 controls) | 100 (+20 abstention) |
| Supplementary hybrid | 100 | 100 |

---

### 4.5 Reporting and decision rule (fixed before execution)
**Tables:** overall; by fault category (code, configuration, interacting); by challenge tag (§3.3); by bias-audit label (§3.4); by service. Plus a per-case ledger (case × method: rank of every gold symbol and file, top-10 list).

**Metrics:**
- Recall@1/5/10 (strict all-gold and any-gold), MRR, nDCG@10;
- gold-file and gold-symbol accuracy@1, root-cause localization;
- evidence coverage; abstention precision/recall (final architecture);
- latency, index time, memory.

**Statistics:** paired tests, cluster-bootstrap CIs and effect sizes (§5).

**No winner from aggregates alone.** A method is called better than another only if:
- the paired test is significant after Holm correction;
- the 95 % CI of the paired difference excludes 0;
- the direction holds in the majority of bias strata with enough cases.

Otherwise the result is "no demonstrated difference". Strata where a method wins or loses are reported either way.

**Scorer independence:**
- Existing metric code is reused (`retrieval/e1.py`, `retrieval_bench/`, `scripts/analysis_e1_bootstrap.py`).
- Any new scoring code is implemented by Rafique or Taha to the written spec in §4.3. Claude validates it against 10 hand-scored cases before use.
- **Sign-off:** Claude signs the results report (as the reviewer, named as Claude) only after the per-case inspection. Ruhan then reviews the report and gives or withholds the experiment sign-off.

## 5. Statistics

### 5.1 Paired comparisons
All comparisons are paired on the same case IDs. Binary metrics (Recall@k, accuracy): exact McNemar; across all four methods, Cochran's Q first. Continuous per-case metrics (reciprocal rank, nDCG): Wilcoxon signed-rank. Effect sizes: paired difference with 95 % CI; matched-pairs rank-biserial for Wilcoxon. Multiple comparisons: Holm correction over the pre-declared family (final vs each baseline; baseline pairs).

### 5.2 Clustering
Cases sharing a service or fault family are not independent. Confidence intervals use a **cluster bootstrap by service** (10,000 resamples, fixed seed), and results are reported per service and per challenge tag.

### 5.3 "Repeated runs" (A4 §5, R&D): what is repeated and why
**A4 wording (FACT):** "Results must come from repeated runs (for example three or more seeds or data splits), reported as mean and standard deviation, with a significance test where differences are small." A4 itself names data splits as one acceptable kind of repeated run. A split is still not a replicate, so the two sources of variation are measured separately, and neither is manufactured.

| Question | Retrieval (deterministic) | Diagnosis + Repair (LLM, 2×2) |
|---|---|---|
| What is repeated | The full evaluation of one fixed method, once on each of **5 disjoint stratified partitions** of the 100 cases (20 per partition) | (a) the same, on 5 partitions of the 120 cases (24 per partition); (b) separately, a **replicate study**: the same cases re-run with identical configuration |
| What changes between runs | Only which cases are evaluated | (a) only the cases; (b) nothing in the inputs; only the model's own run-to-run behaviour can differ |
| What stays fixed | Method, configuration, index, k, scoring, tie-break | Model ID and version, temperature, prompts (hash), tools, context budget, attempts, time limit |
| Seeds | None: the methods have no randomness, so seeds would give SD = 0 by construction | Not varied; temperature is not raised to create spread |
| Comparability | The partition file (seed 2026, stratified by outcome class and service) is committed before any run and **identical for every method and condition**, so per-partition differences are paired | Same partitions as retrieval where the cases overlap; replicate runs use byte-identical requests |
| What the SD means | How much performance moves across different samples of cases (difficulty heterogeneity) | (a) same as left; (b) reported as an agreement rate, not folded into (a) |

**Why partitions and not seeds or replicates.** Retrieval is deterministic. A3 temperature-0 replicates of the LLM were near-identical (RC1: r0=35, r1=12, r2=8 agreeing; free tier 18/18 identical patch hashes, `a4-claims.md` §1). Re-running unchanged configurations would report SD ≈ 0. That is honest but carries no information, and buying spread by raising temperature or randomising tie-breaks would evaluate a different system than the one shipped. Case sampling is the variation that matters for a claim about unseen incidents.

**Why 5 partitions.** A4 asks for "three or more". An SD from 3 values is very unstable. 5 × 20 keeps each partition large enough to contain every outcome class and several services. Known limitation: on 20 cases, Recall moves in steps of 0.05, so the per-partition SD is coarse.

**Inference does not rest on the SD.** Significance and effect sizes come from the full set: paired tests on identical case IDs (§5.1) and cluster-bootstrap CIs (§5.2). The partition mean ± SD is the A4-required summary format; the paper says this explicitly.

**Replicate study (b).** 20 stratified cases × G1 × 2 extra replicates (reduced from 30, owner-approved). Report per-case outcome agreement and patch-hash agreement. If agreement is high, the single-replicate main design is empirically justified. If it is low, the paper reports it as a threat to validity, and the main-table SD is presented alongside it.

### 5.4 Honesty rules
Per-case ledger for every method; failures and negative results are reported; no significance is claimed without a test; if the final architecture does not beat the best baseline, that is the finding.

---

## 6. Separate experiment: the supervisor's 2×2 (L0/G0/L1/G1)

> **WITHDRAWN (team decision, 4 Dec 2026).** The revised plan compares BM25-only, embedding-only, graph-only and the final hybrid under evidence conditions A and B (§4.1a). The 2×2 is not implemented, scheduled or run. §6 is kept as history only. The official brief (`docs/Assignment#4.pdf` §4) requires a comparison of at least two alternatives, which §4 satisfies.

### 6.1 Design
| Condition | Retrieval | Feedback |
|---|---|---|
| L0 | Graph OFF | off (3 fresh attempts) |
| G0 | Graph ON | off |
| L1 | Graph OFF | on (attempts see visible test output) |
| G1 | Graph ON | on |

Everything else fixed: model ID and version, temperature, prompts (hash recorded), tools, context budget, time limit, 3 attempts. Hidden tests run once on the final patch and never feed back. This is a **separate experiment** from the four-way retrieval comparison (§4). It measures diagnosis and repair, not ranking.

**What "Graph ON/OFF" means (DECIDED by owner, 2 Dec 2026):**
- **Graph ON (G0, G1):** the complete final architecture.
- **Graph OFF (L0, L1):** the same architecture with **only** Graph-Guided Retrieval disabled. Semantic Anchor Discovery, Hierarchical Retrieval and Evidence-Based Ranking stay on.
- **Feedback ON/OFF** is an independent second factor.
- Graph OFF is **never** replaced by BM25. BM25, pure Graph and Semantic are the separate baselines of the four-way comparison (§4).

Only one thing changes between L and G, which is what the supervisor asked for ("isolates the effects of graph retrieval"; his concern was that "the final condition introduces several changes simultaneously"). The implementation needs a single `graph_traversal` switch whose OFF state skips only that stage. The ablation table names the arms "L = Graph OFF", not "lexical". The A3 2×2 (BM25 vs BM25+graph, 35 sites) stays as prior evidence.

**Attempt-1 sharing (DECIDED by owner, with conditions; FACT from code):**
- The gateway's exact-request cache key covers provider, model, full message list, tools, temperature, max tokens, seed, replicate index and reasoning effort. It does **not** include the condition (`agent/gateway.py:275-289`).
- Attempt 1 calls `propose_edit(context, None)` in both F0 and F1 (`repair/loop.py:168-175`). Feedback is attached only from attempt 2, and only in F1.
- So, within one (case, Graph arm) pair, the diagnosis calls and the attempt-1 patch call are byte-identical between F0 and F1, and the second arm gets them as cache hits. No code change is needed.

Owner's conditions and how each is met:
- **Same incident, repository state and first-attempt output:** a hit only happens on byte-identical requests, and the same retrieval/evidence artifact feeds both arms.
- **Only later feedback behaviour differs:** later attempts carry `attempt_index` in the key, and F1's carry the feedback text, so they are always distinct requests.
- **No leakage from one arm's later execution:** worktrees and sandboxes are per run; nothing from attempt ≥2 is cached under an attempt-1 key.
- **Recorded:** every call logs `cache_hit`, and the report states which calls were shared.
- The replicate study (§5.3 b) uses a distinct `replicate_index`, so it never reuses these calls.

**Disclosed property:** F0's later attempts re-send attempt 1's prompt (under a new `attempt_index`). At temperature 0 they will often reproduce the same patch. That is how "retries without information" behave against "retries with feedback", and it is reported, not changed.

### 6.2 Outcomes recorded per case-run
Diagnosis class correct; exact target correct; abstention correct; patch produced; patch valid (applies, within policy); reproducer red→green; hidden regressions green; relevant existing tests green; unrelated-change check; hardcoded-output (literal-copy) check; attempts used; tokens in/out; latency; failure reason (categorised for D4).

### 6.3 Variation for A4 "mean ± SD"
Mean ± SD over 5 stratified partitions of the 120 cases (§5.3). Factor effects: paired McNemar plus cluster bootstrap. Interaction: the per-case contrast (G1−G0) − (L1−L0) ∈ {−2…2}, with a bootstrap CI and a sign-flip permutation test. Run-to-run model behaviour comes from the separate replicate study (§5.3 b).

### 6.4 Throughput plan at 1 request per minute (no run starts before owner approval)
**Limits.**
- **1 RPM:** tested and confirmed by the owner on our setup.
- **Provider terms (FACT, read 2 Dec 2026):**
  - "Each account is limited to 1 successful request per minute before the first top-up and up to 10 per minute after" (docs.beatapi.io/free-models). The 429 text says "per account", and account limits apply "however many API keys it has" (docs.beatapi.io/quick-guide).
  - Extra keys are free but are for separating apps and environments, not for extra throughput (docs.beatapi.io/faq/keys-security).
  - The ToS forbids attempts to "bypass safety, rate-limit, authentication, billing, or access controls" (beatapi.io/terms-of-service).
  - Multiple accounts: not stated in the public docs. **The owner confirmed on 2 Dec 2026 that BeatAPI permits our use of several authorised accounts independently** (owner-provided; keep that confirmation with the project evidence). Each account keeps its own 1 RPM limit, and no single account is ever exceeded.
  - 429 carries `Retry-After` / `retry_after_seconds` (docs.beatapi.io/errors).
  - No batch endpoint is documented.
- **Plan basis:** 1 RPM **per account**, with N owner-configured accounts (§6.5). The top-up route (10 RPM) is out because the budget is USD 0.

**Call model (estimate; the pilot replaces it with measured values).** Calls per case-run C = D + p + f·e·p:
- D = diagnosis calls, including tool turns;
- p = calls per patch attempt (ASSUMPTION: 1);
- f = probability that attempt 1 fails the visible tests;
- e = extra attempts used after a failure (at most 2).

Measured on 12 easy repaired dev runs: D ≈ 3.3 (40 calls / 12 runs) with f ≈ 0 (`free_model_live_runs.md`). Controls need no patch, so D only: about 2.5 (abstention 1, runtime 2–4).

| Level | D | f | e | C per fault run | F0+F1 pair, unshared | F0+F1 pair, attempt-1 shared |
|---|---|---|---|---|---|---|
| Low | 3 | 0.3 | 1.5 | 4.45 | 8.9 | 4.9 |
| Central | 4 | 0.5 | 1.6 | 5.8 | 11.6 | 6.6 |
| High | 7 | 0.7 | 1.8 | 9.26 | 18.5 | 10.5 |

A shared pair costs D + p + 2·f·e·p: the diagnosis and attempt 1 are paid once, and the later attempts of both arms are paid separately. For control cases F0 ≡ F1 completely (no patch), so the whole run is shared.

**Request counts and runtime at 1 RPM, with attempt-1 sharing:**

| Stage | Units | Calls low / central / high | Hours at 1 RPM (central) |
|---|---|---|---|
| Retrieval Stage A (BM25, Graph, Semantic) | 300 evals | 0: local, no API | 0 |
| Retrieval Stage B (final architecture) | 120 evals | 0: Semantic Anchor Discovery runs **locally**, no API (owner-approved) | 0 |
| Dev Stage B pilot on **6** dev cases (never frozen cases) | 12 pairs | 59 / 79 / 126 | 1.3 |
| **2×2, fault cases** | 100 cases × 2 Graph arms = 200 pairs | 980 / **1,320** / 2,104 | **22.0** |
| 2×2, controls | 20 × 2 = 40 pairs | 100 | 1.7 |
| Replicate study (no sharing: distinct `replicate_index`) | 40 runs (20 cases × 2) | 178 / 232 / 370 | 3.9 |
| Robustness / prompt injection (D5) | **40** inputs | ~120 | 2.0 |
| **Total** | | **1,437 / 1,851 / 2,820** | **24 / 31 / 47 h** |
| Total + ~10 % for 429/5xx retries | | **1,581 / 2,036 / 3,102** | **≈ 26 / 34 / 52 h** |

**Savings from attempt-1 sharing** (same stages, without sharing: 2,385 / 3,011 / 4,616 calls = 40 / 50 / 77 h): **948 / 1,160 / 1,796 calls saved ≈ 39 % of all API calls.** The 2×2 on fault cases stays the most expensive stage (~70 % of calls). Extra savings happen when the model abstains or misdiagnoses a fault case (no patch, so the whole pair is shared); they are not counted here.

Local sandbox time per case (30 s – 2 min) hides behind the 60 s request spacing if the scheduler pipelines one case's local work while another waits for its API slot. Without pipelining, add roughly 30–50 %.

**Other savings that do not change any result:**
1. Retrieval and evidence are computed once per (case, Graph arm) and reused by both feedback arms (deterministic, hashed inputs).
2. Exact-request cache as above. A hit is only possible on byte-identical requests.
3. Short, targeted context; no duplicate tool reads (already in the pipeline).

**Scheduler requirements (WP10):** one global 1 RPM token bucket per account; key *aliases* only in records; honour `Retry-After` on 429, else exponential backoff with jitter, max 5 retries, then mark the case-run `PROVIDER_FAILED` (not a model failure); checkpoint after every call and resume by run ID; dedupe by request hash; sanitized error records (no headers, no key material); record case, method, condition, model, prompt hash, key alias, timestamp, status, latency, tokens, retries. Local retrieval, indexing and sandbox work run in parallel worker processes, capped by CPU/memory; API calls never exceed the global bucket.

**Measurement:** API wait time, model latency, local retrieval time and sandbox time are logged separately per case-run, so bottlenecks are reported, not guessed.

### 6.5 Multi-account execution (deadline: submission 6 Dec 2026, 23:59 PKT)
**Mechanism (implemented, not yet used on real accounts).**
- **Credentials (owner decision, 2 Dec 2026):** all six accounts' keys live in the git-ignored `.env`: `BEATAPI_API_KEY` (worker_1) and `BEATAPI_API_KEY_2` … `BEATAPI_API_KEY_6`, entered by the owner. Never copied into code, docs, tests, logs or reports. Before every commit: gitleaks on the staged diff, staged file list checked, `.env` absent.
- One runner process per account: `worker_1` … `worker_6`. Keys are Settings fields `beatapi_api_key[_N]`, supplied only by the owner.
- Each account has its own pacing state, run lock and Retry-After block.
- The existing job scheduler (`scripts/parallel_eval.py --provider beatapi --slots worker_1,…`) is the global queue: it hands the next ready job to whichever account is free and refuses accounts with no key.
- Jobs are (case batch × Graph arm × feedback arm). Each F1 job `deps` on its F0 job, so the shared first attempt comes from the shared response cache (atomic writes) and is not sent twice.
- Retries are opt-in (`beatapi_max_retries`): a 429 waits Retry-After plus jitter, 5xx/connection errors back off exponentially, and the same request bytes are re-sent. When retries run out, that worker halts and the remaining jobs go to healthy workers.
- Logs carry the account label only.

**Measured rate per account.**
- Today's pacing waits 90 s after the previous request *finished*. 65 calls took 131 min (≈ 121 s per call), so generation is ≈ 30 s.
- With the interval set to 62 s (60 s + 2 s margin; Settings refuses < 60 s), the cycle is ≈ 92 s, i.e. **≈ 0.65 calls/min per account**. Pool efficiency is assumed at 85 % (dependencies, batch tails).
- Use 62 s only after a real 10-call check on one account shows no 429s (run with `scripts/beatapi_pool_check.py`; result recorded in §6.6).

**Hours of API time** (calls from §6.4 + 10 % retry allowance: low 1,581 / central 2,036 / high 3,102):

| Accounts | Effective calls/h | Low | Central | High |
|---|---|---|---|---|
| 1 | 33 | 48 h | 62 h | 94 h |
| 2 | 66 | 24 h | 31 h | 47 h |
| 3 | 100 | 16 h | 20 h | 31 h |
| 4 | 133 | 12 h | 15 h | 23 h |
| 5 | 166 | 9.5 h | 12 h | 19 h |
| **6 (planned)** | **199** | **8 h** | **10 h** | **16 h** |

The experiment window, from dataset freeze (4 Dec 18:00 PKT) to the end of runs (5 Dec 22:00 PKT), is 28 h. That needs ≥ 73 calls/h (central) or ≥ 111 calls/h (high), i.e. ≥ 3 or ≥ 4 accounts. **Owner decision: six accounts are the planned configuration**, giving about 10 h central and 16 h high, so one or two accounts can fail without missing the window. Local parallel sandbox load (6 Docker sandboxes at once) is checked in the Dev Stage B pilot.

**If an account becomes unavailable:**
- Retries exhausted, or 401/403 (not retried): that worker halts and its running job is marked failed.
- Pending "auto" jobs flow to healthy workers. The failed job is resumed deliberately (`--retry-failed`); the runner skips cases whose records exist, so no call is repeated except the interrupted one.
- Throughput falls by 1/N, and the schedule is re-checked against the table above at once.
- The run lock prevents two processes on the same account.

**Gates (PKT).**

| Gate | Deadline | Owner | If missed |
|---|---|---|---|
| Dev Stage A tiny cases ready (existing A3 dev cases, no construction) | 2 Dec | — | — |
| Shared tooling + `task case:verify` | 3 Dec 12:00 | Rafique | first batch cannot be reviewed |
| New lab service, suite green 3× | 3 Dec 14:00 | Taha builds → Claude verifies | its cases move later |
| **Continuous review:** final cases arrive in batches of 10; Claude reviews each batch on arrival (target: report within 3 h); rejected cases go back to their builder | 3 Dec 18:00 → 4 Dec 17:30 | Rafique + Taha → **Claude** | backlog reported in each batch report |
| TF-A4-dev (20) built | 3 Dec 22:00 | Rafique + Taha | pilot moves; nothing else waits |
| TF-A4-dev reviewed (steps 1, 5, 7); per-case review time measured | 4 Dec 08:00 | Claude | throughput re-planned |
| Final architecture code frozen (incl. `graph_traversal` switch) | 4 Dec 12:00 | Rafique, Taha | owner decision |
| TF-A4 runner mode, Graph ON/OFF conditions, jobs-file generator, review folder in the leak guard delivered | 4 Dec 12:00 | **Rafique + Taha** | pilot slips; owner decision |
| Keys for worker_2 … worker_6 entered in `.env` | before 4 Dec 13:00 | Ruhan (operational) | fewer accounts |
| Six-account real check (connectivity, parallel jobs, cache/F0→F1, interrupt + resume, throughput) | 4 Dec 13:00 | Claude runs | fewer accounts; schedule re-checked |
| Last **new** final batch | 4 Dec 14:00 (moved from 16:00 to leave a correction loop) | Rafique + Taha | late cases get a single review before the planned freeze |
| Dev Stage B pilot (6 cases) passes: harness, difficulty, Graph/feedback switches, parallel + resume, leak-guard canary | 4 Dec 15:00 | Claude runs; Rafique/Taha fix defects | fix before freeze |
| Last resubmission of corrected cases | 4 Dec 16:30 | Rafique + Taha | case stays REJECTED for the planned freeze |
| **Dataset freeze: ≥ 100 accepted fault cases + 20 accepted controls** (planned) | **4 Dec 18:00** | Claude proposes (acceptance report) → **Ruhan approves or rejects** | latest safe freeze **5 Dec 12:00**; after that the high-case runs no longer fit |
| Retrieval research experiment: runs (local), per-case inspection, bias analysis | runs 4 Dec 20:00; analysis 5 Dec 12:00 | Claude | — |
| 2×2 + controls finished | 5 Dec ~06:00 (central, 6 accounts) | Claude (runs unattended) | replicate/robustness shrink first |
| Replicate study + robustness finished | 5 Dec 12:00 | Claude | report what finished, labelled |
| Human-evaluation ratings collected | 5 Dec 18:00 | Rafique + Taha administer the external raters; Claude analyses | report what was collected |
| Statistics, error analysis, A3-vs-A4 comparison, Claude's evaluation and testing reports; results-regeneration script (Rafique) verified by Claude from a clean clone | 6 Dec 12:00 | Claude (analysis), Rafique (script) | — |
| Ruhan reviews Claude's reports; experiment and testing sign-off given or withheld | 6 Dec 16:00 | **Ruhan** | submission states what is unsigned |
| Paper/docs final, package verified from a clean clone, demo rehearsed | 6 Dec 21:00 | all; Claude runs the clean-clone check | 3 h buffer to 23:59 |
| Submission | 6 Dec 23:59 | **Ruhan** | — |

### 6.6 Real-account checks (results as measured; Dev Stage A)
| Date (PKT) | Check | Result |
|---|---|---|
| 2 Dec 2026, 21:10 | `beatapi_pool_check.py --accounts worker_1 --calls 10 --interval 62` (tiny prompts, retries on, cache off) | **10/10 OK, 0 × 429, 0 retries**; 594 s in total, **1.01 calls/min**; per-call wall time 63–64 s, one at 84 s. **62 s spacing is safe on worker_1.** Tiny prompts generate in ~1.5 s; real diagnosis calls took ~30 s (A3 measurement), so the planning rate stays ≈ 0.65 calls/min per account. Output: `runs/pool_check/20261202-210959/` (git-ignored) |
| — | Six-account connectivity + aggregate throughput | **Not run:** keys for worker_2 … worker_6 are not yet in `.env` |
| — | Parallel jobs, cache sharing / F0→F1 dependency, interrupt + resume on real accounts | **Not run:** needs ≥ 2 configured accounts and the Dev Stage A cases through the runner |

---

## 7. Workload allocation

**Roles (owner decision, 2 Dec 2026; replaces the earlier "Ruhan owns all testing and evaluation"):**
- **Rafique:** dataset construction, architecture, benchmark implementation, fixing rejected cases.
- **Taha:** dataset construction, retrieval integration, benchmark implementation, fixing rejected cases; deployment; paper lead.
- **Claude (AI reviewer and evaluator):** independent verification and acceptance of every case, the retrieval experiment repeating A3, the bias audit, all evaluation runs, the statistical analysis and evidence-backed evaluation reports.
- **Ruhan:** project oversight, review of Claude's reports, approval of the dataset freeze, experiment and testing sign-off, final submission. No case-by-case review, no benchmark implementation, no dataset construction. He keeps final authority to reject the dataset as a whole or withhold sign-off when the evidence is inadequate. His operational duties: entering keys in `.env`, keeping the review machine running and starting Claude's sessions.

Team: Ruhan, Rafique, Taha. Taha's commits appear under Rafique's GitHub account (§"Attribution" below).

| Work package | Owner | Support | Acceptance evidence |
|---|---|---|---|
| WP1 Requirements traceability + current-state report | Claude (maintains) | — | `docs/research/a4-requirements-traceability.md`; Ruhan reviews |
| WP2 Secret and Git exposure audits and security testing (running gitleaks, reviewing findings) | Claude | — | traceability doc §2; Ruhan reviews |
| WP2b gitleaks job in CI with an allowlist for the known false positives (implementation) | Rafique (CI owner) | — | CI run shows the job; Claude checks it fails on a planted fake key |
| WP3 Experiment design freeze (this ADR: scoring rules, decision rule, partition seed, bias-audit scheme): specification only; any code goes to WP16 | Claude (drafts) | — | ADR accepted by Ruhan; config hashed |
| WP4 One new lab service with its own passing suite (simplified from 3, owner-approved) | Taha | Rafique | suite green 3× in the sandbox (Claude verifies) |
| WP5 Dataset construction, all of it (split in §7.1): fault injection, reproducible Docker setup, logs/traces/reproduction steps, gold files/symbols from the injected fault, expected diagnosis/repair, predefined + hidden tests, regression checks, difficulty/challenge tags, manifests and provenance (incl. `build_assistant`); **correction of rejected cases** | **Rafique + Taha** | — | validator green 3×; coverage and leak-scan scripts pass; Claude's review log |
| WP6 **Independent case acceptance** (§3.7, all 9 steps, every final case) + review record + evidence + bias audit; lighter review for TF-A4-dev; freeze proposal | **Claude** | — | `review_log.csv`, `datasets/tf-a4/review/`, acceptance report; **Ruhan approves or rejects the freeze** |
| WP7 Pure Graph ranker; Semantic baseline wired to the shared harness; any new scoring code to the §4.3 spec | Rafique | — | unit checks; method doc (§4.1); Claude validates the scorer on 10 hand-scored cases |
| WP8 Final architecture in the real `investigate` path, incl. the `graph_traversal` switch | Rafique (anchors, traversal, ranking), Taha (hierarchical narrowing, integration, UI evidence display) | — | §4.2 spec written before Stage B; Claude's integration tests |
| WP9 **Retrieval research experiment, repeating A3** (§4.0, §4.5): run BM25, Semantic, pure Graph and the final architecture on the 100 accepted cases + 20 controls, per-case inspection, bias analysis, stratified tables, paired statistics, A3-vs-A4 comparison, results report | **Claude** | — | `results/tf-a4/retrieval/…` + regeneration command + Claude's report; **Ruhan's sign-off** |
| WP10 Evaluation scheduler / six-account worker pool: implemented (`5ccd811`). Any further change is implementation | Rafique (maintenance) | Taha | Claude's real-account checks (§6.6) |
| WP11 Run the pilot, 2×2, replicate study; statistics; failure analysis | Claude (execution, analysis) | Rafique, Taha fix defects | `results/tf-a4/2x2/…`; Ruhan's sign-off |
| WP12 Robustness (40 inputs), prompt injection, hallucination, human evaluation, latency/cost (D5–D7) | Claude (design, execution, analysis) | Rafique, Taha: any harness code; recruit, brief and collect the external raters (they never rate) | P6-S09/S10/S11 outputs |
| WP13 Security hardening *implementation* (guards), CI/container images, public deployment | Taha | Rafique | Claude's security suite and E2E test pass on the deployed link |
| WP14 Paper (method, related work, system), AI card, architecture doc incl. graph explanation, pitch, Lean Canvas, AI tool declaration (must state that Claude reviewed the cases and ran the evaluation), product docs | Taha (lead), Rafique (retrieval/dataset sections) | Claude supplies every number and drafts the evaluation sections; Ruhan reviews | E1–E5, F1–F4 |
| WP15 Final testing report (evidence-backed) | Claude | — | report; **Ruhan signs off or withholds** |
| WP16 **Benchmark execution plumbing** (owner decision 2 Dec 2026): TF-A4 runner mode and freeze guard, evidence collection for the new cases, Graph ON/OFF condition definitions (`graph_traversal` switch), jobs-file generator (batches × arm × F0→F1 deps), `task case:verify`, the review folder added to the leak guard's forbidden roots, any other code needed to execute the benchmark | Rafique (runner mode, evidence collection, `case:verify`, leak-guard entry), Taha (conditions, jobs-file generator) | — | Claude runs them on the Dev Stage A cases and the pilot; defects go back to the owner |
| WP17 **Oversight:** review of Claude's reports, freeze approval, experiment and testing sign-off, final submission | **Ruhan** | — | sign-off notes; submission |

Dependencies: WP3 → WP5 → WP6 → WP9/WP11 → WP17. WP4 before WP5's later batches. WP7 and WP8 run in parallel with WP5. WP10 before WP11. Nothing is tuned on TF-A4-v1.

### 7.1 Dataset construction split (owner decision, 2 Dec 2026: Rafique and Taha build everything; Claude reviews; Ruhan builds and reviews no cases)

| Item | Rafique | Taha |
|---|---|---|
| Shared tooling (by 3 Dec 12:00) | TF-A4 manifest fields (§3.5), design-matrix CSV + coverage script, gold-leak scan, validator support for the new service | — |
| Lab | existing `shop_api`, `worker` | **1 new lab service** + its own passing suite (by 3 Dec 14:00) |
| TF-A4-dev (20, by 3 Dec 22:00) | 10: code, interacting, graph-dependency kinds | 10: configuration and control kinds |
| Known-fault candidates (~110) | **55 code-fault** + **12 interacting-fault** (code + config across files) | **45 configuration-fault** (env vars, Compose overrides, precedence, wrong consumer) |
| Controls (20) | — | **10 infrastructure** (read-only; existing live outage tooling) + **10 abstention** |
| Benchmark plumbing (WP16; `case:verify` by 3 Dec 12:00, the rest by 4 Dec 12:00) | TF-A4 runner mode, evidence collection, `task case:verify`, review folder in the leak guard | Graph ON/OFF conditions, jobs-file generator |
| Architecture (WP7, WP8, by 4 Dec 12:00) | pure Graph ranker, Semantic baseline wiring, anchors, traversal, ranking | hierarchical narrowing, integration |
| Total cases | 77 + tooling | 75 + new service |

Rules for both:
- Every case carries a `builder` provenance field.
- The uniqueness key (§3.2) is checked by script across both builders' cases.
- Cases go to Claude's review queue in batches of 10, starting 3 Dec 18:00. The last **new** batch arrives by 4 Dec 14:00, so that rejected cases can be corrected (last resubmission 4 Dec 16:30) before the planned freeze.
- Each manifest records the builder's AI assistant (`build_assistant`), for the reviewer-independence disclosure (§3.7).
- **Ruhan builds no cases, reviews no individual case and implements no benchmark code** (owner decisions, 2 Dec 2026).
- Neither builder uses the evaluated model (GLM-5.3-Flash) to write, validate or label anything.
- Coverage of the §3.3 challenge tags is checked jointly against the design matrix every evening.

**Load check (INFERENCE).** Rafique and Taha now carry both the dataset (~150 cases) and the final-architecture implementation (WP7, WP8) before 4 Dec. This is the main schedule risk. The 2-hour pull-forward of the last new batch (to 4 Dec 14:00) adds to it. Claude's review is limited by sandbox time, not by a person's hours (§3.7 throughput).

**Attribution.**
- Taha's commits are pushed from `Rafique610`, so the author name is not proof of who did the work. Candidate past commits that match Taha's A3-proposal tasks (BugsInPy subset: `c91a167`, `ece1a2a`; failure analysis: `ab499c2`) are **to be confirmed by Taha and Rafique**. They are not reassigned here.
- From now on, Taha sets his own `git config user.name` / `user.email` in his clone. Commits then carry his name as *author* even when pushed through Rafique's account, and PR descriptions name him.
- No past commit is rewritten.

---

## 8. Open questions (blocking items marked ●)

Resolved by the owner, 2 Dec 2026: three members; 120-case composition; four-way retrieval on the same 100 cases; 1 RPM per account; ~110-candidate buffer; 20-case dev set; Graph OFF = final architecture minus Graph-Guided Retrieval only; attempt-1 sharing with conditions (§6.1); **direct pushes to `main`, no PR workflow** (P6-S14 §K); **keys in `.env`**; **six accounts**; **Rafique + Taha build the whole dataset; Claude reviews every case and runs the evaluation; Ruhan oversees and signs off**; development stages (§3.8); simplifications (1 new service, local anchor discovery, repeat study 20, robustness 40, pilot 6); supervisor email approved.

1. ● **Supervisor agreement** for the retrieval-architecture change (A4 §2; rubric B3). Email approved by the owner on 2 Dec 2026; no email integration is connected here, so the owner sends it. The architecture is not described as supervisor-approved until his reply is on file.
2. **Free-tier records as official A4 records** (previously reserved as "ADR 0004" in `a4-claims.md` §4.7): folded into this ADR. Accepting it accepts BeatAPI free-tier runs as official, with provider and limits recorded per run.
3. **Calendar (owner, 2 Dec 2026):** submission **6 Dec 2026, 23:59 PKT (hard)**; demo expected 7 Dec ≈ 08:00 PKT (not confirmed). The demo is not development time. Gates in §6.5.
4. ● **Implementation capacity:** Rafique and Taha own the dataset (~150 cases), the final architecture (WP7, WP8) **and** the benchmark plumbing (WP16), all due 4 Dec. Ruhan takes none of it (owner decision). This is the main schedule risk; the slack is the latest safe freeze (5 Dec 12:00).
5. ● **Review machine and sessions:** Claude's reviews and runs need the review machine on (Docker running) from 3 Dec 18:00 to submission, a Claude session started for each batch and run, and keys 2–6 in `.env` before 4 Dec 13:00. Without these, the affected reviews are BLOCKED, not skipped.

## 9. Consequences
- Large dataset build (120 complex, validated cases) on the critical path; batches of 10 let evaluation tooling be tested on early batches (dev use only, never for tuning against frozen cases).
- The A3 split, RC1 2×2 and claims C1–C9 remain as A3-continuity evidence; the paper reports them separately.
- The current product G arm is relabelled "hybrid" in all A4 tables.
- **Floor-effect risk:** the free model already failed to finish on one real FastAPI bug (6 calls, 25-min limit; `free_model_live_runs.md`). If TF-A4-v1 is so hard that most runs fail in every condition, no factor effect can be seen. The dev-case pilot calibrates difficulty before the freeze. A case is never made easier after the freeze.
- **AI reviewer:** case acceptance and evaluation are done by Claude, not by a team member. The paper and the AI tool declaration say so, together with the independence limits in §3.7.
- **Schedule risk:** ≈30–58 h of 1 RPM API time (§6.4) plus dataset construction sit on the critical path. A slip in either leaves no time to re-run.

## 10. How to revert
Set Status to REJECTED; `a4-claims.md` §4 (65-case G1 subset on the A3 split) and the ≥50 line in the domain index apply again. No code depends on this ADR at the time of writing.
