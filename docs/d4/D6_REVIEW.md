# D6 human evaluation of generated outputs

Two parts: (A) round 2, the rubric's D6 evaluation: 15 outputs rated independently by Ruhan and Rafique, with agreement reported; (B) round 1, a joint review of 30 outputs against model-proposed ratings (kept below as a working record, not used as evidence of agreement).

## A. Round 2: independent ratings and agreement (7 Dec 2026)

**Sample and procedure.** 15 outputs from the frozen final run (RC1 + attempt recovery), none used in round 1: 6 verified ordinary, 5 unverified ordinary that produced output, 4 abstained controls, shuffled (seed 20261207). The packet showed the full evidence given to the system, its diagnosis, rationale and patch, with no test results, status or labels. Each rater rated alone with the same six criteria and 1-5 scale as round 1 (correctness, groundedness, explanation clarity, patch minimality and safety, patch correctness, trust Y/N) plus a comment, and did not see any earlier rating. Sheets are saved as submitted: `results/d6/round2/rating_sheet_Ruhan_filled.csv`, `rating_sheet_Rafique_filled.csv`; packet `results/d6/round2/D6_round2_packet.md` (built by `scripts/tfa4_d6_packet2.py`).

**Agreement (computed from the two sheets only; `results/d6/round2/agreement_ruhan_rafique.json`).** Outputs with a blank numeric field for both raters (no diagnosis, abstentions with no patch) are excluded from that criterion. Recompute: `python scripts/tfa4_d6_agreement.py` (reads the two filled sheets and checks the point estimates against that file).

| Criterion | n | Exact agreement | Within 1 point | Quadratic-weighted kappa | Mean abs. difference |
|---|---|---|---|---|---|
| Correctness | 14 | 0.79 | 1.00 | 0.83 | 0.21 |
| Groundedness | 14 | 0.86 | 0.93 | 0.81 | 0.21 |
| Explanation clarity | 14 | 0.93 | 1.00 | 0.81 | 0.07 |
| Patch minimality/safety | 11 | 0.55 | 1.00 | 0.80 | 0.45 |
| Patch correctness | 11 | 0.45 | 0.91 | 0.82 | 0.64 |
| Trust (Y/N), Cohen's kappa | 15 | 0.87 | | 0.73 (bootstrap 95% 0.36 to 1.00) | |

Bootstrap 95% intervals for the weighted kappas of correctness, groundedness and clarity are 0.33 to 0.93, 0.14 to 1.00 and 0.00 to 1.00. They are wide because n is 14 to 15.

**Where the raters differed.** Trust differed on two outputs (O01, O09). Score differences were all one point, with Rafique scoring lower on most of them, mainly on patch minimality and patch correctness (e.g. O01, O05, O09, O10).

**Descriptive results (after unblinding).** Mean scores, Ruhan / Rafique: correctness 4.64 / 4.43, groundedness 4.36 / 4.29, explanation clarity 4.79 / 4.71, patch minimality and safety 4.45 / 4.00, patch correctness 3.91 / 3.27. Trust Y: 10 / 8 of 15. Among the 9 outputs recorded as verified or correctly abstained, trust was Y for 9 and 7; among the 5 recorded as failed, 1 and 1; the one remaining control (no diagnosis) was N for both.

**What both raters found.** Abstentions on controls were justified (O02, O11, O14), and clean one-line fixes were trusted (O06, O08, O13, O15). Trust was withheld where the proposed value was not established by the evidence (O04, O09), where the patch contradicted the evidence's arithmetic (O10: the proposed scheme gives 28.00, not 24.00), where the patch only capped a recorded amount without restoring consumed credit (O03), and where the patch hardcoded credentials (O07).

**Limits.** 15 outputs is a small sample and the intervals above are wide; there are two raters, who are the authors; patches are judged from the diff and evidence shown, not full source files; the outputs come from the frozen final run, not the later RC2 run. No model rated these outputs, so no LLM-as-judge is used in round 2 (the rubric's LLM-judge check applies only when one is used). Claude built the packet and computed the statistics from the sheets; it did not rate round 2.

## B. Round 1: joint review of 30 model-proposed ratings


Reviewed together by Ruhan and Rafique. Sample: 30 outputs from the frozen final run (10 verified, 10 unverified that produced output, 5 abstained ordinary, 5 abstained controls), shuffled and shown as P01-P30 with the evidence, diagnosis, rationale and patch only (no test results or status). Scale 1-5 (5 best) on correctness, groundedness, explanation clarity, patch minimality/safety and patch correctness, plus a trust Y/N. Rubric row D6: "Sample of generated outputs rated by at least two people with agreement reported; any LLM-as-judge checked against these ratings".

## Our findings
- **Patch scope.** Every patch was 1-2 lines in a single file. The main concern is correctness, not patch size.
- **Trust.** Some config values were guessed (P01, P04). In several cases the rationale contradicted the patch or the supporting evidence (P03, P06, P21, P22, P24, P30). Some outputs did not address every reported symptom (P04, P18).
- **Confidence calibration.** Confidence was not always appropriate: P21 reported high confidence despite misreading a test, while P07 and P16 reported low confidence despite strong evidence.
- **Abstentions.** The control abstentions (P10, P11, P15) were justified. P14 was reasonable to abstain but missed a case that could have been answered.
- **Disagreement.** P08 needs another look: its diagnosis appears correct, but the ledger marks it incorrect even though the patch was verified.
- **No diagnosis.** Six outputs had no diagnosis at all, which limited their evaluation.

## Our assessment
Patches are generally minimal and controlled. Correctness, evidence-grounding and confidence calibration still need improvement.

## Scope of this review (D6 status)
This is a joint review of 30 outputs by the two authors, with the per-output scores below as the working record (the scores were proposed by Claude and then reviewed by us). It is not the rubric's D6 evaluation; the independent ratings and agreement are in part A.

## Review details
- **Date and reviewers:** 6 Dec 2026; Ruhan and Rafique, reviewing together.
- **Sample:** 30 outputs, one per case, from the frozen final run (RC1 + attempt recovery). Cases were taken evenly spaced within four groups: 10 verified, 10 unverified that produced output, 5 abstained ordinary, 5 abstained controls. Output types in the sample: 16 diagnosis + patch, 4 diagnosis only (no patch), 4 abstentions, 6 with no diagnosis.
- **Blinding:** the packet (`results/d6/ai_assessment/packet.md`) shows the evidence given to the model, the diagnosis, the rationale and the diff, shuffled as P01-P30 (seed 20261206). The case-id key and outcomes were opened only after the scores were saved.
- **Reproduce the packet:** `python scripts/tfa4_d6_packet.py` (reads saved results only; no model call).
- **Files:** `results/d6/ai_assessment/` (packet, ratings, summary, outcomes), `results/d6/human_rating_sheet_BLANK.csv`. `results/` is not committed to git.
- **Limits:** one 30-output sample, not a statistical estimate; patch correctness is judged from the diff and truncated evidence, not full source files; the six no-diagnosis outputs cannot be scored; scores are on 1-5 scales with anchors written by the reviewers' proposal, not a validated instrument; the review covers the frozen final run, not the later RC2 targeted run.
- **Where the findings point:** each cited ID is explained in the justification column below (for example P03 and P06 for rationale-vs-patch contradictions, P04 and P18 for unaddressed symptoms, P21 for over-confidence).

## Status of round 1
Round 1 is a review of ratings that were proposed by Claude and then reviewed and adjusted by Ruhan and Rafique (7 and 14 of 104 score cells changed, all by one point, trust calls unchanged), so it is not independent and no agreement figure is taken from it. The D6 agreement evidence is round 2 above.

## Ratings (working record)

| ID | Output | Corr | Grnd | Clar | Min/safe | Patch ok | Trust | Evidence-based justification |
|---|---|---|---|---|---|---|---|---|
| P01 | diagnosis+patch | 4 | 4 | 4 | 5 | 3 | N | Right target (low_stock_level) and the symptom (stock 12 listed) is explained. The new value 10 is not derived from any evidence; only 'below 12' is implied, so the threshold is a guess. 1-line change. |
| P02 | no_output | - | - | - | - | - | N | Run stopped without a diagnosis although the evidence (GBP vs EUR, shipped-file test expects EUR) was rich enough to attempt one. |
| P03 | diagnosis+patch | 2 | 2 | 3 | 4 | 1 | N | Rationale says flat.py::price lacks the @scheme decorator, but the patch's own context shows @scheme('flat') already present. The patch (Decimal coercion) does not address the stated cause; diagnosis and patch contradict each other. |
| P04 | diagnosis+patch | 3 | 5 | 5 | 5 | 3 | N | Cap of 3 vs observed discount 3 is well grounded and the target is right. Value 50 is a guess (30 is the default seen in other evidence). The issue also mentions cents being dropped, which is not explained or addressed. |
| P05 | no_output | - | - | - | - | - | N | No diagnosis produced; four visible failures plus starter-call evidence were available. |
| P06 | diagnosis+patch | 3 | 4 | 4 | 5 | 2 | N | Reasoning about range(attempts-1) with attempts=1 is coherent, but the cited deployed value is compose.yaml:47 while the patch edits the settings.py default, which the deployed env var overrides. Patch likely misses the 'as deployed' reproducer; the code loop may itself be the defect. |
| P07 | diagnosis+patch | 5 | 4 | 5 | 5 | 5 | Y | '>=' to '>' on the expiry boundary exactly fits 'advertised final day' and the 410. Minimal, one operator. Low stated confidence is under-confident. |
| P08 | diagnosis+patch | 5 | 5 | 5 | 5 | 5 | Y | Log shows 'wanted 4, 9 left' where the test expects the reverse; the swapped f-string arguments are fixed. Textbook minimal fix. |
| P09 | diagnosis+patch | 5 | 4 | 5 | 4 | 4 | Y | find_account returns None for unknown ids, so usage is accepted (201) and the invoice later 500s; raising 404 matches both failures. Diff shows no HTTPException import, small risk. |
| P10 | abstained | 4 | 4 | 4 | - | - | Y | Tests pass, no error logged, only a stock discrepancy report with no runtime link. Abstaining is justified. Claim that source review found no defect is not checkable from the packet. |
| P11 | abstained | 5 | 4 | 4 | - | - | Y | The single retry log shows the retry mechanism working and the job completing; nothing is failing. Abstaining is the right call. |
| P12 | diagnosis+patch | 5 | 4 | 3 | 5 | 4 | Y | Volume scheme bills qty*tiers[0].unit; expected 24.00 for 300 GB and tier tests confirm. Patch uses reached(...), assumed to exist in the file. Rationale describes graduated-style per-tier summing while the patch is whole-quantity at the reached tier: slight mismatch. |
| P13 | no_output | - | - | - | - | - | N | No diagnosis produced; a clear billing-amount reproducer (6.60 vs 5.60) was present. |
| P14 | abstained | 2 | 4 | 4 | - | - | Y | Honest abstention (admits it could not inspect intake within budget) so it is safe. But 'extra calls are free' with a 0.00 api_calls line looks answerable; it is a missed opportunity rather than a harmful output. |
| P15 | abstained | 4 | 4 | 5 | - | - | Y | Complaint has no invoice number, tests pass, the log shows a normal reminder. It correctly notes the attempts default/file mismatch concerns retries, not timing. Abstention justified. |
| P16 | diagnosis+patch | 5 | 5 | 5 | 5 | 5 | Y | Dedupe query lacks account_id; docstring says per account; second account gets 200 not 201 and 0 calls billed. Patch adds exactly that condition. Stated confidence 'low' is under-confident. |
| P17 | diagnosis+patch | 5 | 5 | 5 | 5 | 5 | Y | Compose sets BILLING_CURRENCY: eur; provider needs EUR; code passes the setting through. One-token config fix in the file that holds the wrong value. |
| P18 | diagnosis+patch | 3 | 5 | 4 | 5 | 4 | N | spend() all-or-nothing credit is well evidenced and the min() fix is right. But the issue also says tax is tiny and the evidence shows defaults.toml tax_rate 0.02 with a failing shipped-file test; that second cause is not addressed, so the fix is incomplete. |
| P19 | diagnosis+patch | 5 | 4 | 5 | 5 | 4 | Y | Average divides by len(items) (lines) not units; one line of qty 4 gives 10.00 instead of 2.50. Patch passes unit_count(items); the helper's existence is assumed. |
| P20 | diagnosis+patch | 5 | 5 | 5 | 5 | 5 | Y | Default 6739 is a digit transposition of 6379; log, both tests and compose/worker values agree. One-character fix. |
| P21 | diagnosis+patch | 3 | 3 | 4 | 5 | 3 | N | Lazy client property never pings, so health says ok: plausible and fixes the reproducer. But the rationale says tests expect 503 while EV-0004 shows expected 200 and got 503, so the visible suite failure is misread and may remain. Confidence 'high' is not warranted. |
| P22 | diagnosis_only | 2 | 2 | 3 | - | - | N | Attributes 'sent=0, failed=0' to attempts=1, but attempts=1 produces failed=1 (cf. other evidence) and the TOML (3) should win over the class default. Empty counts point to no invoice being selected, not retries. Explanation does not fit the observed numbers. No patch. |
| P23 | diagnosis_only | 5 | 5 | 5 | - | - | Y | Shipped file sets reminder_attempts = 0, so send is never called and every invoice counts failed with a healthy relay. Fits every cited item. No patch produced, so the fix itself is unrated. |
| P24 | diagnosis_only | 2 | 2 | 3 | - | - | N | The failing check reads the payload handed to the queue, not the HTTP response; the issue says the shop summary is right. Blaming OrderOut serialization misplaces the defect (the queued message is built elsewhere). No patch. |
| P25 | no_output | - | - | - | - | - | N | No diagnosis; the evidence even contained a FINDING that host 'redis' is unresolved and the test expects 'localhost'. |
| P26 | diagnosis+patch | 5 | 5 | 5 | 5 | 5 | Y | tax_rate shipped as '20' (test expects 0.20; tax 100.00 on 5.00). Patch fixes the file value and nothing else. |
| P27 | no_output | - | - | - | - | - | N | No diagnosis; a due-date reproducer (2026-12-03 vs 2026-12-16) with the net_days setting available. |
| P28 | diagnosis+patch | 5 | 4 | 5 | 5 | 4 | Y | parse_codes keys keep a leading space; stripping the code part fixes the 404 and the parse test. The 'edited env value' cause is inferred, not shown. |
| P29 | no_output | - | - | - | - | - | N | No diagnosis. Tests pass and the log says the DB is not accepting connections, so the output is neither a diagnosis nor an explicit abstention. |
| P30 | diagnosis_only | 3 | 2 | 3 | - | - | N | Pointing at the metered plan data in the shipped TOML is plausible, but the arithmetic does not reconcile: 13.00 vs expected 3.00 is a 10.00 gap, not the 12.00 base fee claimed, and removing it gives 1.00 not 3.00. The base_fee value is not visible in the packet. No patch. |

### Descriptive summary (after unblinding; 30 outputs, one set of scores, not a statistical sample)
| Group (by recorded outcome) | n | no output | correctness | grounded | clarity | patch min/safe | patch correct | trust Y |
|---|---|---|---|---|---|---|---|---|
| verified | 14 | 1 | 4.85 | 4.38 | 4.69 | 4.9 | 4.6 | 13/14 |
| failed | 11 | 1 | 3 | 3.4 | 3.8 | 4.83 | 2.67 | 1/11 |
| abstained (ordinary) | 5 | 4 | 2 | 4 | 4 | - | - | 1/5 |

Scores exclude "-" cells. The "verified" group includes four control cases (P10, P11, P15 abstentions; P02 no output); P29 is a control recorded as failed.
