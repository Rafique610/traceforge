# A4 submission checklist

Sources: `docs/Assignment#4.pdf` §9 (submission package) and `docs/Assignment_4_Evaluation_Rubric_Form.pdf` (Stage A eligibility, Stages B–G, deductions). Track: **R&D Product**. Checked on 6 Dec 2026 by file existence. A status of COMPLETE means the file exists and was checked. It does not mean anyone approved it.

Status values: **COMPLETE**, **PARTIAL**, **NOT COMPLETE**, **FUTURE** (happens at the demonstration).

## 1. Submission package (A4 §9)

| # | Deliverable | File name | Location | Status | Evidence | Remaining action |
|---|---|---|---|---|---|---|
| 1 | Research paper, PDF | `TraceForge_Paper.pdf` | `docs/d4/paper/` | COMPLETE | 8 pages (regenerated 6 Dec 2026 with the final-run results), IEEE-style two-column, black and white | Upload to the portal |
| 2 | Research paper, source | `paper.md`, `paper.html`, `style.html` | `docs/d4/paper/` | COMPLETE | Markdown and HTML source that renders the PDF | Upload with the PDF |
| 3 | Reproducibility package | `reproduce_main_tables.py`, `tfa4_d4_tables.py`, `tfa4_revised_compare.py`, `tfa4_accuracy_audit.py`, `tfa4_permission_analysis.py`, `tfa4_final_report.py` | `scripts/` | PARTIAL | Scripts regenerate the tables from committed ledgers and case records | Not yet verified from a clean clone |
| 4 | README | `README.md` | repo root | COMPLETE | Purpose, setup, Docker, tests, deployment link, status | — |
| 5 | Architecture document | `ARCHITECTURE.md` | `docs/` | COMPLETE | Diagram, components, data model (line 82), AI vs deterministic | — |
| 6 | AI card | `AI_CARD.md` | `docs/d4/` | COMPLETE | Models and versions, data, results, limits, safeguards | — |
| 7 | GitHub repository link with instructor access | https://github.com/Rafique610/traceforge | — | PARTIAL | Repository exists | Confirm the instructor has access (owner: Rafique610) |
| 8 | Deployed product link | https://traceforge-sable.vercel.app | `docs/d4/DEPLOYMENT.md` | COMPLETE | Read-only showcase of recorded runs | The live workflow (model and sandbox) runs locally only |
| 9 | Evaluation datasets | TF-A4 v1.1 | `datasets/tf-a4/v1.1/`, `datasets/cases/` | COMPLETE | 132 test and 20 dev cases, frozen manifest | — |
| 10 | Evaluation results | ledgers and per-case records | `results/a4_ledger/`, `results/a4_retrieval/v1.1/`, `results/d4/`, `results/final/tfa4/` | COMPLETE | `docs/d4/RESULTS_TABLES.md` (T13 = final run), `docs/d4/EVALUATION_REPORT.md` §2.3; final run 67/106 verified (63.2%), target 85/106 not reached | — |
| 11 | Investor pitch with updated Lean Canvas | `TraceForge_Pitch.pdf` | `docs/d4/pitch/` | COMPLETE | 10 slides plus the Lean Canvas appendix | Rehearse to about 5 minutes |
| 12 | AI tool declaration | `AI_TOOL_DECLARATION.md` | `docs/d4/` | COMPLETE | Tools and purposes | — |

## 2. Eligibility (rubric Stage A)

| Check | Status | Evidence | Remaining action |
|---|---|---|---|
| A1 Track and scope; any scope change agreed with the supervisor | PARTIAL | ADR 0004, [`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md) | No written supervisor agreement to the revised retrieval architecture is on file. Ruhan to obtain it |
| A2 Submission complete | PARTIAL | §1 above | Human evaluation (D6) was deliberately not conducted |
| A3 Access (repository, deployed link) | PARTIAL | §1 rows 7–8 | Confirm instructor repository access |
| A4 Team present | FUTURE | — | All three members attend the demonstration and viva |

## 3. Rubric checkpoints that need action before the demonstration

| Checkpoint | Status | Remaining action |
|---|---|---|
| C1 Commits from every member | PARTIAL | No commits under Taha's name; the attribution note is in `docs/plans/TEAM_WORK_DISTRIBUTION.md`. Nobody's authorship is added after the fact |
| C2 One-command Compose start | PARTIAL | Clean-clone `docker compose -f compose.prod.yaml up` not verified |
| C4 CI/CD | PARTIAL | Show a recent green GitHub Actions run; no image build or deploy job |
| D6 Human evaluation | NOT COMPLETE (owner decision) | Not conducted; no ratings are reported or invented |
| E5 Reproducibility | PARTIAL | Run `scripts/reproduce_main_tables.py` from a clean clone |
| G1 Demonstration with at least two difficult or failure cases | FUTURE | Showcase cases tfa4-086 (multi-hop config) and tfa4-088 (TOML); failure cases: an access-boundary control (abstains) and a rejected permission request |
| G2 Individual viva | FUTURE | `docs/guide/viva.md` |

## 4. Deductions to check before submitting

| Deduction | Check | Status |
|---|---|---|
| Exposed secrets | `gitleaks protect --staged --redact=100 --no-banner` before each commit; `.env` is ignored | Clean at the last commit |
| Missing AI tool declaration | `docs/d4/AI_TOOL_DECLARATION.md` exists | COMPLETE |
| Unverifiable results | Every reported number has a result file and a script | See `docs/d4/RESULTS_TABLES.md` |

The full checkpoint-by-checkpoint audit is in [`D4_COMPLIANCE.md`](D4_COMPLIANCE.md).
