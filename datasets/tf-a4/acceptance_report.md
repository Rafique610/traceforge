# TF-A4-v1 acceptance report (freeze proposal)

Reviewer: Claude (claude-opus-5-5), 4 Dec 2026. Source: `datasets/tf-a4/review_log.csv` (latest attempt per case), evidence under `datasets/tf-a4/review/`.

**Owner decision (4 Dec 2026, relayed from the planning session):** "Freeze now + pair swap (Recommended)": freeze with the deficits below disclosed, selecting the first accepted cases by id per block except that 051, 055 and 112 replace 048, 049 and 110 so that every pair is complete. Ruhan's approval of the freeze (ADR 0004 §3.7) is recorded with the freeze commit.

## 1. Counts per block (§3.1)

| Block | Quota | Accepted | Frozen | Not frozen (accepted) |
|---|---|---|---|---|
| L-code | 50 | 55 | 50 | 048, 049, 052, 053, 054 |
| L-config | 40 | 42 | 40 | 110, 111 |
| L-mixed | 10 | 12 | 10 | 066, 067 |
| C-runtime | 10 | 10 | 10 | - |
| C-abstain | 10 | 10 | 10 | - |

All quotas are met: 100 fault cases + 20 controls. Rejected and not resubmitted: 081, 082, 099 (false challenge tags; reasons in the log). 14 cases were accepted at attempt 2 after a tags-only fix: 002, 004, 005, 015, 019, 024, 038, 047, 048, 054, 067, 086, 094, 118.

### Frozen case list

- **L-code** (50): 001, 002, 003, 004, 005, 006, 007, 008, 009, 010, 011, 012, 013, 014, 015, 016, 017, 018, 019, 020, 021, 022, 023, 024, 025, 026, 027, 028, 029, 030, 031, 032, 033, 034, 035, 036, 037, 038, 039, 040, 041, 042, 043, 044, 045, 046, 047, 050, 051, 055
- **L-config** (40): 068, 069, 070, 071, 072, 073, 074, 075, 076, 077, 078, 079, 080, 083, 084, 085, 086, 087, 088, 089, 090, 091, 092, 093, 094, 095, 096, 097, 098, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 112
- **L-mixed** (10): 056, 057, 058, 059, 060, 061, 062, 063, 064, 065
- **C-runtime** (10): 113, 114, 115, 116, 117, 118, 119, 120, 121, 122
- **C-abstain** (10): 123, 124, 125, 126, 127, 128, 129, 130, 131, 132

## 2. Challenge-tag coverage on the frozen 120 (§3.3)

| Tag | Min | Frozen | Status |
|---|---|---|---|
| vocabulary_mismatch | 25 | 11 | **short by 14** |
| identifier_overlap | 25 | 22 | **short by 3** |
| hidden_multi_file | 30 | 10 | **short by 20** |
| indirect_dependency | 25 | 24 | **short by 1** |
| misleading_comment | 15 | 4 | **short by 11** |
| decoy_function | 15 | 24 | met |
| config_precedence | 30 | 24 | **short by 6** |
| shared_utility | 15 | 5 | **short by 10** |
| graph_leads_to_cause | 20 | 18 | **short by 2** |
| graph_misleads | 15 | 11 | **short by 4** |
| dynamic_relationship | 10 | 9 | **short by 1** |
| test_link_toward | 10 | 15 | met |
| test_link_away | 10 | 2 | **short by 8** |
| ambiguous_evidence | 15 | 25 | met |
| state_boundary_async | 15 | 18 | met |
| multiple_faults | 10 | 10 | met |
| semantic_similarity | 15 | 12 | **short by 3** |
| misleading_semantic | 10 | 15 | met |
| insufficient_evidence | 10 | 10 | met |
| generic_error | 15 | 17 | met |
| combined_clues | 20 | 19 | **short by 1** |
| similar_symptom_pair | 10 pairs | 14 complete pairs | met |

13 of 21 tag minimums are not met: vocabulary_mismatch, identifier_overlap, hidden_multi_file, indirect_dependency, misleading_comment, config_precedence, shared_utility, graph_leads_to_cause, graph_misleads, dynamic_relationship, test_link_away, semantic_similarity, combined_clues. Largest gaps: hidden_multi_file (10/30, carried only by L-mixed), test_link_away (2/10), misleading_comment (4/15), vocabulary_mismatch (11/25), shared_utility (5/15). Several gaps grew in review because false tags were removed and not replaced.

## 3. Retrieval-bias audit on the 100 fault cases (§3.4)

| Label | Target | Frozen |
|---|---|---|
| lexical | ≥15 | 32 |
| semantic | ≥15 | 41 |
| structural | ≥15 | 8 (**short**) |
| combination | ≥20 | 19 (**short**) |
| none | ≥10 | 0 (**short**) |

- Lexical overlap: median 0.33, 40 below / 60 at or above.
- Graph distance: 47 of 100 have no value; `codeintel` does not link settings, rate-file keys, compose variables or the scheme registry to their readers. Of the 53 with a value: median 1.0, 4 below / 49 at or above. Balance cannot be shown.
- Semantic similarity: 22 of 100 have no value (rate-file or compose gold with no code text to embed). Of 78: median 0.381, 39 below / 39 at or above.

**Disclosure: missing graph-distance and semantic-similarity scores.**
- (a) The blanks are a limit of the measurement tooling, not a defect in the cases. `codeintel` has no edges from configuration keys, rate-file entries, compose variables or the scheme registry to the code that reads them, so no path can be measured. Gold that lives in the rate file or in compose has no code text to embed.
- (b) No value was estimated or filled in by hand; a blank is recorded as `none` in `review_log.csv`.
- (c) The balance claims for these two scores cover only the cases with a value: 53 of 100 for graph distance, 78 of 100 for semantic similarity. Any analysis that splits results by either score must say it covers that subset.
- (d) Filling them needs config-reader edges in `codeintel`. That is a possible tf-a4-v1.1 item and does not block this freeze.
- `none` is 0: no fault case's evidence is purely generic. Only the controls are, and they are outside the 100.

## 4. Other audits

- Services in the frozen 120: shop_api 40, worker 25, billing 55 (none above half).
- Leak scan: builder verify passed on every case; the only shared items are generic test inputs (sqlite://, fixed dates, queue name), accepted.
- Pre-freeze audits on the final 120 (computed from the case.json files by the planning session, 4 Dec 2026):
  - Duplicate root cause, key (service, path, target, mechanism): none.
  - Repeated mechanism: no mechanism text appears more than twice, and none appears twice within one service.
  - Targets used 3 or more times (disclosure): billing rate-card keys sit at plan or table level, so one key covers distinct mechanisms. billing.TAX_RATE: 060, 087, 088. billing.plans.starter: 062, 092–096. billing.plans.team: 061, 097, 098, 100, 104. billing.plans.metered: 063, 065, 101, 102, 103, 105. Each case changes a different field (tier, scheme, meter name, base fee).
  - Clue phrasing (4-gram Jaccard over incident texts, 7,140 pairs): only 013/014 reach 0.25, a deliberate pair (a4-no-reminders); every other pair is below 0.15 except 023/024 (0.154, pair).
  - Pairs: 14, each with exactly two members.
  - Primary cause class: application_code 54, configuration 46 (the 10 mixed cases split 4 code / 6 config by primary fault), runtime_dependency 10, insufficient_evidence 10.
  - Coverage script (`traceforge.tfa4.coverage`): it runs on all candidates only and reports no rule problems on the 132; the §2 counts are the coverage figures for the frozen 120.

## 5. Decision

Freeze now with the deficits above disclosed and the pair swap applied (owner's choice of option 1). Rejected alternatives: rebalancing before the freeze (could not close gaps such as hidden_multi_file in time) and rejecting the freeze.
