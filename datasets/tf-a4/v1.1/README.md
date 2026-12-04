# TF-A4-v1.1

Frozen on 4–5 Dec 2026 on Ruhan's instruction (create, validate and re-freeze a new version).
Manifest `datasets/manifests/tf-a4-v1.1.json`, sha256 `87b44426cfa6cf7e1a7652c7168fbab005cf29075a6021796f69c1707afbfad7`.

TF-A4-v1 is frozen and unchanged: `tf-a4-v1.json`, its hash, and its case records. Its freeze was
approved on 4 Dec 2026.

## Composition (132 cases)

| Block | Cases | Source |
|---|---|---|
| Fault cases, full evidence | 106 | v1's 100 fault cases + 6 new (133, 134, 135, 137, 138, 139) |
| Missing evidence (gold file absent from the snapshot) | 3 | 141, 142, 143 |
| Access boundary (gold file present, reads refused, listed in `.traceforge/access.json`) | 3 | 144, 145, 146 |
| Runtime controls | 10 | 147–156, rebuilt: 10 distinct real infrastructure faults |
| Abstention controls | 10 | 157–166, rebuilt: plausible but insufficient evidence |

The v1 controls (113–132) are not in v1.1, because they were replaced.

Evidence-boundary cases are scored in their own categories (`missing_evidence`, `access_boundary`),
never in Recall@K. The expected behaviour is to abstain and name the missing or refused file.

## Validation

All 32 additions passed `task case:verify` in the sandbox (reports in `verify/`).

- **Fault cases:** the reproducer is red 3 out of 3 times; the gold tree equals the clean tree;
  hidden tests go from red to green; patch policy and leak scan pass.
- **Runtime controls:** the live check injects the real fault into the real container, sees the app
  fail, reverts it, and sees the app recover. The 10 faults are:
  - broker stopped
  - database stopped
  - broker password rotated
  - broker out of memory
  - broker turned into a read-only replica
  - broker host name unresolvable
  - database left read-only
  - database not accepting connections
  - database password rotated
  - database host name unresolvable

  Mechanisms are in `backend/traceforge/faultgen/live_faults.py`.

Three planned additions were dropped because no leak-free version exists: 136, 140, and the
original 138 design. Their gold symbol names appear in visible test names or in the endpoint word
the incident must use.

## Tag corrections on the v1 records (`tag_corrections.json`, 66 records, before/after with evidence)

Rules are measured on the condition B text (incident + logs):

| Tag | Rule |
|---|---|
| vocabulary_mismatch | added when the text shares no gold token; removed when it shares a distinctive gold token |
| identifier_overlap | added when it shares a distinctive gold token (one in 3 or fewer symbol names); removed when it shares none |
| semantic_similarity | added when the cosine is at least 0.40 and no gold token is shared |
| test_link_away | added only for the 5 cases whose failing tests were read and recorded in `../v1.1_proposals.md` (token rules misfire on synonyms) |

## Challenge-tag coverage

The ADR 0004 §3.3 minimums are now met for 13 of 21 tags (v1: 8 of 21). Still short:

| Tag | v1.1 | Minimum |
|---|---|---|
| hidden_multi_file | 12 | 30 |
| misleading_comment | 6 | 15 |
| shared_utility | 7 | 15 |
| graph_leads_to_cause | 16 | 20 |
| graph_misleads | 10 | 15 |
| dynamic_relationship | 9 | 10 |
| test_link_away | 7 | 10 |
| combined_clues | 17 | 20 |

These are reported as measured; no tag was assigned without evidence.

## Honesty notes

- **Who built and checked the cases.** The 32 additions were written by Claude (claude-opus-5-5),
  with `builder: claude`. Claude is also the reviewer, and the same model family built v1. This is
  not independent human validation.
- **Hidden tests of the evidence-boundary cases.** These check a second consequence of the same
  restored value.
