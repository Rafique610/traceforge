# A4 requirements traceability matrix and current state

**Date:** 2 December 2026. **Repo state:** `main` @ `41d2cf2`, level with `origin/main` (fetched today). **Owner:** Claude maintains this matrix as the independent evaluator; Ruhan reviews it (owner decision, 2 Dec 2026: Claude reviews every case and runs the evaluation, Ruhan oversees and signs off; ADR4 §3.7, §7).
**Sources:** **SUP** = supervisor email, 18 Nov 2026 (`Assignment_3_TraceForge/Evidence/Supervisor_Email_Response.txt`, ¶ numbered from "The project attempts…" = ¶1); **A4** = `docs/Assignment#4.pdf`; **RUB** = `docs/Assignment_4_Evaluation_Rubric_Form.pdf` (marks in brackets); **ADR4** = `docs/adrs/0004-a4-evaluation-design.md`.
**Status values:** MET · PARTIAL · NOT STARTED · BLOCKED · CONFLICT · UNKNOWN. "DOC-CLAIM" = stated in a project doc, not re-run today.

## 1. Matrix

| # | Source | Requirement | Interpretation | Current implementation | Required change | Owner | Verification | Status |
|---|---|---|---|---|---|---|---|---|
| R1 | SUP ¶1; A4 §2 | Limit scope to config + application-code failures in a controlled Docker environment | Infra faults appear only as read-only evidence | Outcome classes `configuration`, `application_code`, `runtime_dependency` (no patch), `insufficient_evidence`; read-only socket proxy | None | — | Contract enums; collector refuses writes (tests) | MET (DOC-CLAIM + code) |
| R2 | SUP ¶2 | Justify single tool-calling agent vs multi-agent | Single agent, structured workflow | One pipeline agent (`agent/pipeline.py`), typed tools | Paper/AI card section stating the measured reason | Taha (writing) | Section exists, cites C4/RC1 | PARTIAL |
| R3 | SUP ¶3 | Explain graph construction, evidence→code linking, ranking | Node/edge types, AST, imports, calls, config, tests, traversal limits, ranking, dynamic gaps | `codeintel/` (ast + Compose → networkx), `retrieval/graph_ranker.py` | Architecture doc section + diagram, extended for the final architecture (ADR4 §4.2) | Rafique (content), Taha (doc) | Doc reviewed against code by Claude | PARTIAL |
| R4 | SUP ¶4 | 2×2 isolating graph retrieval and test feedback | L0/G0/L1/G1, all else fixed | RC1 2×2 on 35 sites (C4); feedback never exercised (all first attempts passed) | Re-run on TF-A4-v1 so feedback is exercised (ADR4 §6) | Claude (runs, analysis); Ruhan signs off | Per-condition ledger; interaction effect reported | PARTIAL |
| R5 | SUP ¶5 | ≥50 labelled examples per implemented AI component | Superseded upward by A4 D1 (≥100) | A3 split 151 cases / 35 independent sites | TF-A4-v1: Retrieval 100, Diagnosis 120, Repair 100 | Rafique + Taha build; Claude accepts each case; Ruhan approves the freeze | Freeze record + counts | NOT STARTED |
| R6 | SUP ¶6 | Distinguish code-only datasets (SWE-bench/BugsInPy) from config/infra | Report per category; one does not validate another | 14 BugsInPy FastAPI bugs validated, no model result (C7) | Report BugsInPy separately; never pooled with TF-A4-v1 | Claude | Separate table | PARTIAL |
| R7 | SUP ¶7 | Establish the actual root cause; similar-symptom and insufficient-evidence cases | Injected-fault ground truth, paired similar-symptom cases, abstention cases | Seeded faults; 12 abstention cases in A3 split | ADR4 §3.6 ground-truth procedure; 10 similar-symptom pairs; 10 abstention controls | Rafique + Taha build; Claude reviews (ADR4 §3.7) | Validator + Claude's review log | NOT STARTED |
| R8 | SUP ¶8 | Patch + isolated validation; no deployment/recovery; keep approval | Hash-bound approval | Sandbox runner; review bound to patch SHA-256, 409 on mismatch | None (security suite must prove it, R24) | — | Security test: changed patch invalidates review | MET (code), test pending |
| R9 | SUP ¶9 | Not only LLM-generated tests | Predefined reproducers + hidden regressions, hidden from model | Reproducer + hidden suite + literal-copy check; leak guard | Same for TF-A4-v1; leak scan by script | Rafique + Taha build; Claude verifies | Leak-scan output | MET for A3 split; NOT STARTED for TF-A4-v1 |
| R10 | SUP ¶10 | Defer MoE/SSD offload | — | Deferred | None | — | — | MET |
| R11 | SUP ¶11 | Complete workflow: detection, evidence, root cause, retrieval, patch, sandbox, report | One executed spine | Spine exists (`investigate` → repair → sandbox → review); "detection" = incident creation | Final architecture must sit in this path (ADR4 §4.2) | Rafique, Taha | End-to-end test through real frontend | PARTIAL |
| R12 | SUP ¶12 | A3 ≈40–45 % with working E2E + initial evaluation, no scattered partial modules | — | A3 delivered; post-A3 side modules (`retrieval_next`, `index`, `analysis`, `regression`, `agent/rc2`) are opt-in and off the spine | Keep them frozen; reuse only the Semantic baseline code | Rafique | Not imported by the product path | PARTIAL |
| R13 | SUP ¶13 | Proposal structure, 10–15 verified references, alternatives, costs, business model, responsibilities | Carried into A4 paper/pitch | A3 proposal | References re-verified for the paper | Taha | Every reference resolves | PARTIAL |
| R14 | A4 §2; RUB B1 [8] | All core proposal features working end to end in the deployed product | — | Spine works locally; no public deployment | Deploy; hosted diagnosis path (P6-S08) | Taha (deploy), Claude (tests) | Live demo on the public link | PARTIAL |
| R15 | RUB B2 [5] | Real frontend, backend, AI, data stores, external services | — | React UI, FastAPI, Postgres, BeatAPI, GitHub intake | E2E test through the real UI | Claude (E2E test) | Recorded run | PARTIAL |
| R16 | RUB B3 [3]; A4 §2 | A3 feedback addressed; scope changes agreed with supervisor | New retrieval architecture is a significant change | A3 feedback text not on disk (P6-S13 BLOCKED); supervisor email **approved by owner 2 Dec; not sent** (no email integration connected) | Owner sends the email; obtain A3 feedback | Ruhan | Written reply on file; architecture not called approved until then | BLOCKED (awaiting supervisor) |
| R17 | RUB B4 [4] | Robust handling of errors, invalid input, failed AI/API calls, fallbacks, human review | — | Abstention, 409s, retries in gateway | Timeout/capped-output/fallback tests (P6-S10) | Claude (tests); Rafique, Taha (fixes) | Test suite | PARTIAL |
| R18 | A4 §3; RUB C1 [2] | Meaningful commits from every member; branches and PRs for major changes | Three members; Taha pushes through Rafique's account, so author names under-count him | 62 commits: `Rafique610` account 33 (includes Taha's work, split to be confirmed), Ruhan 29; 2 merged PRs (#1, #2) | **Owner decision 2 Dec: direct pushes to `main`, no PR workflow** (P6-S14 §K). Taha commits under his own author name | Owner | `git log` by author | RISK ACCEPTED (PR part of C1) |
| R19 | A4 §3; RUB C2 [3] | Dockerfile per service, one-command Compose for the whole system | — | `backend/Dockerfile`, `frontend/Dockerfile`, `compose.prod.yaml` (db, api, web); `compose.yaml` = db only | Verify `compose.prod.yaml` starts everything from a clean clone | Claude | Clean-clone run log | UNKNOWN |
| R20 | A4 §3; RUB C3 [2]; deduction up to 3 | Env-based config; no keys/passwords in repo or history | — | Pydantic `Settings`; `.env` ignored; see §2 | Add gitleaks to CI with an allowlist for the cache-hash false positives | Rafique (CI job, WP2b); Claude (audit) | §2 below | MET (verified today) |
| R21 | A4 §3; RUB C4 [3] | CI runs tests on every change; build/deploy where possible | — | `.github/workflows/ci.yml`: ruff, pytest (not docker/e2e), frontend lint/test/build, contract drift | Add secret scan; deploy job if host allows | Rafique (CI owner) | Green run link | PARTIAL |
| R22 | A4 §3; RUB C5 [2] | Public link for the evaluation period, incl. inference endpoints | — | None (P6-S02 "no host") | Free host (ADR 0002) | Taha | Link reachable | NOT STARTED |
| R23 | A4 §3; RUB C6 [2] | Log model/tool calls with model + prompt version, latency, cost, errors | — | `llm_calls.jsonl` (model, tokens, latency, ok, cache key) | Add prompt hash/version, tool calls, error class; metrics view (P6-S09) | Rafique (implementation); Claude (verifies) | Sample log + view | PARTIAL |
| R24 | A4 §3 | AI tool declaration | Deduction up to 3 if missing | None | Write it (P6-S13) | Taha | File present | NOT STARTED |
| R25 | A4 §4; RUB D1 [3] | ≥100 held-out labelled examples per main AI component, difficult/edge cases | See ADR4 §1.2 | A3 split 151 (35 independent) | TF-A4-v1 (ADR4 §3) | Rafique + Taha (build), Claude (acceptance) | Counts per component | NOT STARTED |
| R26 | RUB D2 [3] | Suitable metrics, correctly computed, in tables | — | Recall@k/MRR/nDCG, verified repair, abstention | ADR4 §4.3 + regeneration script | Claude | Script recomputes tables from artifacts | PARTIAL |
| R27 | RUB D3 [4] | ≥2 alternatives per main AI task, choice justified | Retrieval: BM25/Graph/Semantic/final; diagnosis: rule baseline vs LLM; repair: F0 vs F1, model comparison | A3: R0/trace_only/L/G; rule vs LLM; local vs hosted (n=12) | ADR4 Stage A/B + 2×2 | Claude | Paired tests | PARTIAL |
| R28 | RUB D4 [2] | Failures categorised by cause, examples, fixes | — | A3 failure analysis (28 failures) | Redo on TF-A4-v1 (P6-S12) | Claude | Error table | NOT STARTED |
| R29 | RUB D5 [3] | Out-of-scope, noisy, adversarial, prompt-injection tests; hallucination rate | — | Untrusted-text handling exists; no measured suite | P6-S10 | Claude | Results table | NOT STARTED |
| R30 | RUB D6 [3] | ≥2 human raters, agreement reported; LLM-judge only if checked | Raters ≠ authors of the outputs | None | P6-S11 | Claude (protocol, analysis); Rafique + Taha recruit and administer raters | Kappa reported | NOT STARTED |
| R31 | RUB D7 [2] | p50/p95 latency, cost per request, failure/fallback rate of the deployed system | — | Ledger has latency/tokens | P6-S09 on the deployed system | Claude | Table | NOT STARTED |
| R32 | A4 §5; RUB E1–E4 [20] | R&D paper 6–10 pp IEEE/LNCS; repeated runs as mean ± SD; significance tests | Splits allowed instead of seeds (ADR4 §5.3) | Not started (P6-S04) | Write from saved results only | Taha (lead), Rafique | Panel checklist | NOT STARTED |
| R33 | A4 §5; RUB E5 [5] | Reproducibility package; a script regenerates the main results table | — | `scripts/reproduce.py` planned (P6-S07); A3 inputs partly off-repo | Package TF-A4-v1 results + one regeneration command | Rafique (script), Claude (clean-clone check) | Clean-clone regeneration | PARTIAL |
| R34 | A4 §6; RUB F1–F3 [5] | README; architecture doc (diagram, data model, AI vs deterministic); AI card | — | README, `docs/ARCHITECTURE.md` exist; AI card missing | Update both; write AI card | Taha | Checklist | PARTIAL |
| R35 | A4 §7; RUB F4 [5] | Pitch, 8–10 slides, updated Lean Canvas | — | A3 Lean Canvas | Update + deck | Taha | Deck | NOT STARTED |
| R36 | A4 §8; RUB G1–G2 [11] | Live demo incl. ≥2 difficult/failure cases; every member presents; individual viva | Absent member scores zero | — | P6-S15; each member explains own code | All | Rehearsal | NOT STARTED |
| R37 | RUB deductions | No thin wrapper; no LLM for deterministic work; reproducible results; real references | — | Deterministic report/metrics; retrieval deterministic | Audit that no LLM does arithmetic/rules (P6-S10) | Claude | Audit note | PARTIAL |
| R38 | Owner, 2 Dec | Final architecture: Hierarchical + Graph-Guided Retrieval with Semantic Anchor Discovery, in the real path | Major change → ADR + supervisor | Not implemented | ADR4 §4.2 spec, then WP8 | Rafique, Taha | Integration tests; Stage B | NOT STARTED |
| R39 | Owner, 2 Dec | Independent BM25/Graph/Semantic on every case; hybrid labelled separately | Current G arm is a hybrid | BM25 exists; pure Graph missing; Semantic in `retrieval_next/` | Pure graph ranker; Semantic wired to the shared harness (Rafique, WP7) | Rafique (build), Claude (runs) | Method docs; Claude's runs | PARTIAL |
| R41 | Owner, 2 Dec | **Repeat the A3 retrieval comparison properly**: four methods on the same 100 independently accepted cases, bias-balanced dataset, per-case bias audit, stratified results, paired stats, no winner from aggregates alone, A3 kept as historical comparison | Substantive research experiment owned and executed by Claude (ADR4 §4.0, §4.5); Ruhan signs off | A3 results exist (C1, P5-S08, fixture benchmark) and are documented as likely BM25-biased | Dataset (Rafique, Taha); methods (Rafique, Taha); runs, inspection, bias analysis, stats, report (Claude); sign-off (Ruhan) | Claude | Per-case ledger, stratified tables, Claude's report, Ruhan's sign-off | NOT STARTED |
| R40 | Owner, 2 Dec | Throughput within provider limits; key labels only | 1 RPM per account; free limit is per account; owner confirmed multiple authorised accounts; ToS bans bypassing limits | Six-account worker pool implemented; keys in git-ignored `.env` (owner decision); real check: see status report | Configure keys 2–6; six-account real check before the pilot | Ruhan (enters keys 2–6), Claude (runs the check) | `scripts/beatapi_pool_check.py` summary | PARTIAL |
| R42 | Owner, 2 Dec | Claude is the independent reviewer of every final case (9 steps, executed, never taken from builders); every attempt in `review_log.csv`; failed/ambiguous/unreproducible cases REJECT or BLOCKED; no acceptance under deadline pressure; Claude named as reviewer, never a member | Builders (Rafique, Taha) never approve their own cases; Ruhan keeps dataset-level authority and sign-off | Protocol (ADR4 §3.7) and the log header are committed; **no case reviewed yet** (no TF-A4 case exists) | `case:verify`, review folder in the leak guard (Rafique, WP16); batches from 3 Dec 18:00 | Claude | `datasets/tf-a4/review_log.csv` + `datasets/tf-a4/review/` evidence | NOT STARTED |

## 2. Security audit (Part 9), 2 December 2026

**Method (OBSERVATION).** gitleaks 8.30.1 (local binary, SHA-256 verified against the release checksums; nothing uploaded) over: all git history on all 9 local and remote-tracking refs (62 commits), the working tree, and the parent project folder. Separately, every credential-like value in the local `.env` files (6 values: DB passwords, OpenRouter, BeatAPI, two AxForge keys) was searched for byte-for-byte, **without printing it**, in the full `git log --all -p` output and in every file under `D:\TraceForge` except `.git`, `node_modules` and `.venv`.

| Check | Result |
|---|---|
| Real credentials in git history (all refs) | **0** occurrences of any of the 6 values |
| Real credentials in tracked or untracked-unignored files | **0** |
| Real credentials anywhere on disk outside the two `.env` files (logs, caches, results, frontend build) | **0** |
| `.env`, `lab/.env` ignored | Yes (`git status --ignored`) |
| `.env.example` placeholders only | Names only, no values (matches `security.md`) |
| gitleaks history findings (115) | All false positives: 104 `"key"` fields in committed `llm_calls.jsonl` files are cache hashes (fields: cache_hit, key, latency_ms, model, tokens…); 5 are deliberate fake fixtures in redaction/intake tests (AWS's published `AKIA…EXAMPLE`, a JWT signed "signature", `sk-or-v1-0123…`); the rest are variable names/placeholders in code and docs |
| gitleaks working-tree findings | Same false-positive classes, inflated by `embed_key` hashes in ignored `runs/…/embed_index` manifests |

**Inventory (local only, never tracked; names only, no value fragments in this public repo):** `TRACEFORGE_OPENROUTER_API_KEY`, `BEATAPI_API_KEY`, `AXFORGE_API_KEY`, `AXFORGE_API_KEY2`, plus two DB passwords.

**Verdict:** no exposure. No rotation needed on this evidence. **Limit:** a key that was used and replaced *before* the current `.env` values would not be caught by the value search; gitleaks' pattern scan found no real-looking key in history, which covers that case as far as its rules allow.

**Archives (OBSERVATION):** the three submission/backup zips in the project folder contain no `.env` file (checked by listing; a byte search cannot see inside compressed archives).

### 2.1 Credential storage (DECIDED by the owner, 2 Dec 2026: keep keys in the git-ignored `.env`; no migration)
The comparison below is kept for the record only. Safeguards in force: `.env` ignored (`git check-ignore` verified), never tracked; before every commit, gitleaks on the staged diff plus a check that `.env` is not staged and no real key value appears.

#### Superseded comparison
**Today (FACT):** real keys live in the git-ignored `D:\TraceForge\repo\.env`. They are read in two places: `Settings` in `backend/traceforge/config.py` (env vars take precedence over `.env`), and the research script `docs/research/model-eval/glm-5.3-flash-beatapi-free/phase1_smoke.py`, which reads `os.environ` and then `.env` directly. `compose.prod.yaml` passes only DB credentials (via `${…}`); no model key enters a container today. The owner's rule: real keys must not be in `.env` or any project file.

| | A. Windows user environment variables | B. Windows Credential Manager (`keyring`) + launcher |
|---|---|---|
| Where the secret is stored | Registry `HKCU\Environment`, **plaintext**, protected only by the Windows account (and BitLocker if enabled) | Windows Credential Locker, **encrypted at rest with DPAPI** bound to the user's logon |
| Who can read it | Every process the user starts **inherits it automatically**: every shell, IDE, Docker CLI, npm script and AI coding tool. Visible with `Get-ChildItem env:` | Only a process that explicitly asks for it. The launcher puts it into the environment of the one command it starts (and that command's children) |
| Protects against | Accidental commit or zip of the project folder | The same, plus offline disk access and casual env dumps. **Not** malware running as the user, which can call the same API |
| Main residual risk | Large exposure surface: every child process gets the keys forever | The launched process tree still has the keys in its env while running |
| Code changes | **None** for the app (`Settings` already reads env vars). `phase1_smoke.py` keeps working | Add `keyring` (one new package, MIT; justified because the standard library has no Credential Manager API). Add `scripts/with_secrets.py` (~30 lines: read the named secrets from keyring, run the given command with them set for that process only, never print). Wrap Taskfile tasks that need keys (`task run`, live runs, `docker compose` for the DB password). **`config.py` unchanged.** `phase1_smoke.py` switched to `Settings` |
| CI / Linux / containers | Unchanged: CI uses GitHub secrets as env vars | Unchanged: no keyring in CI, env vars from GitHub secrets. Containers get keys only through the launched `docker compose` process env, never a file |
| How the owner enters keys (Claude never sees them) | `[Environment]::SetEnvironmentVariable("BEATAPI_API_KEY", (Read-Host "BEATAPI_API_KEY" -MaskInput), "User")` | `uv run python -c "import keyring,getpass; keyring.set_password('traceforge','BEATAPI_API_KEY',getpass.getpass())"` |
| Tests needed | Startup check that `.env` holds no key-like values | The same, plus a launcher unit test with a fake keyring backend, and a test that the launcher never echoes values |
| Effort | Minutes | About half a day, incl. tests |

**Recommendation (INFERENCE): B.** It meets the "not in any file" rule without spraying keys into every process. It needs no change to `config.py`, and the same launcher covers the app, scripts and Compose.

**Migration steps (after approval):**
1. The owner stores each key in the chosen store.
2. Verify the app starts and one live call works.
3. Only then blank the values in `.env` (names stay; `.env.example` unchanged).
4. Re-run the value search (§2) to confirm no key remains in any project file.

No key is rotated: there is no exposure (§2).

**Follow-ups:** (1) add a gitleaks CI job with a `.gitleaks.toml` allowlist for the `llm_calls.jsonl` `key` field and the test fixtures, so the scan can fail on real findings; (2) record key aliases, never values, in every run record (ADR4 WP10).

## 3. Current-state summary (from the 2 Dec architecture audit, `D:\TraceForge\AUDIT_2026-12-02\`)
- **Verified today:** backend suite 1,148 passed, 38 skipped (unit/integration; live Docker/model paths mostly skipped or faked); repo level with origin; secrets clean.
- **Implemented spine:** incident → evidence (read-only proxy) → BM25 + anchors (+ graph features in the G arm) → single-agent diagnosis/abstention → search/replace patch → sandbox (reproducer, hidden suite, literal check) → deterministic report → hash-bound review.
- **Disconnected / opt-in:** `retrieval_next/` (dense/hybrid, NO-GO), `index/`, `analysis/`, `regression/`, `agent/rc2/`.
- **Largest gaps vs A4:** no public deployment (C5); TF-A4-v1 not started (D1); D4–D7 not started; paper, AI card, pitch, tool declaration not started (E, F); team/PR conflicts (C1).
