# TF-A4 corrections and re-audit, 5 Dec 2026

Done by Claude (claude-opus-5-5) under the revised plan. This is not independent human validation:
the same model family built and reviewed the cases. No `case.json` was edited, so the frozen
manifest hash (`manifests/tf-a4-v1.json`) is unchanged. The freeze approval is still Ruhan's.

## 1. Retrieval input (team decision)

Every retrieval method reads `incident_text` only, through `retrieval_bench.a4_gold.incident_query`.
Logs, stack traces, reproduction steps, test names, test output and gold are excluded. Inputs are
in `retrieval/queries.jsonl` (140 rows: 120 frozen + 20 dev); scorer-only gold is in
`retrieval/gold.jsonl`. Regenerate with `scripts/tfa4_retrieval_inputs.py`.

The existing `retrieval_bench` dev loader still builds a "v5" query with the visible-test symptom.
It must not be used for the A4 comparison (owner: whoever wires the A4 runner; flagged to Rafique).

## 2. The 25 "missing from corpus" cases: all Category 1 (accidental omission)

Cases 061–065, 089–098, 100–105, 107–109 and 112. Every gold item exists and is readable in the
repository. None of these is a missing-evidence or access-boundary case.

| Cause | Cases | Fix |
|---|---|---|
| Gold uses the generator's short key (`billing.NET_DAYS`); the corpus unit is the declared settings key `BILLING_NET_DAYS` | all config-key cases | `a4_gold.resolve_gold` maps each gold item to one corpus id, refusing cross-service matches |
| Faulty value is in `lab/billing/defaults.toml`, which the corpus never indexed | 061–065, 089–098, 100–105, 107, 109 | `corpus._toml_values`: TOML lines join the text of their settings key's chunk |
| `billing.plans.<name>` is a TOML sub-table of the `plans` field | 061–063, 065, 092–098, 100–105 | resolves to `cfg:BILLING_PLANS` (the plan table is inside that chunk) |
| Gold `DEFAULT_FILE` is a module constant, not a corpus unit | 112 | alias to `BillingSettings.config_file`, the field whose default it is (same file, line 21) |

Consequence: the `plans.*` cases share one unit (`BILLING_PLANS`), so they are a little easier than
a per-plan unit would make them. This is disclosed, not hidden.

Missing-evidence and access-boundary categories: **0 cases** in v1. Creating them means new cases,
which changes the evaluation population and needs Ruhan's approval (§7).

## 3. Cases 060, 087, 088, 106: labels correct, scorer resolution was wrong

Each patch changes `lab/billing/defaults.toml: tax_rate` (060 also changes `credits.py::spend`),
so the recorded gold `billing.TAX_RATE` is the billing tax rate and is right. The defect was in
resolution:

- `retrieval_bench.types.norm_gold_id` reduces `cfg:billing.TAX_RATE` to `cfg:TAX_RATE`;
- `corpus.qualified_id` stamped the incident's service on any key.

Both made shop_api's `TAX_RATE` (`lab/shop_api/app/settings.py`) count as a hit on a billing
incident. The fixes:

- Original mapping: `cfg:TAX_RATE` (shop_api).
- Corrected mapping: `cfg:BILLING_TAX_RATE`.
- `qualified_id` now keeps the service whose folder declares the key.
- Tests: `tests/retrieval_bench/test_a4_gold.py`.

All 128 fault cases (100 frozen, 8 reserve, 20 dev) resolve with nothing left unresolved.

## 4. Dev/final overlap: 14 final cases, not 13

A recount with `audit/overlap.py` finds 14 pairs, not the 13 previously reported. The list is in
`scripts/tfa4_retrieval_inputs.py: DEV_OVERLAP`.

| Check | Result |
|---|---|
| Same fault family or mechanism | none |
| Incident word Jaccard | 0.06–0.24 |
| Final cases whose patch removes the same original line as a dev case | 9 (024, 046, 056, 063, 070, 074, 080, 081, 086) |

The fault location is shared but the fault is different. A method tuned on dev could learn the
location. Mitigation: every retrieval result is reported on all 100 and on the 86 without overlap
(`gold.jsonl: dev_overlap`). Replacement would change the population and is not done.

## 5. Incident-only retrieval-bias labels (replaces every earlier figure)

`audit/bias_incident.py` uses the query (incident only) and the resolved gold:

- **lexical:** a gold-name token found in 3 or fewer symbol names of the service appears in the
  incident;
- **semantic:** all-minilm cosine of incident to gold chunk is at least 0.40;
- **structural:** the incident names a module or path.

| none | semantic | lexical | combination | structural |
|---|---|---|---|---|
| 40 | 27 | 26 | 7 | 0 |

- 45 of 100 incidents share no gold token at all; the median cosine is 0.35.
- 17 of the 26 lexical labels are plan names ("team", "starter", "metered"). Users say these
  words, so they are legitimate cues, not leaks.
- No incident names a file, module or function. Graph-only retrieval therefore has no lexical
  anchor in the query and must seed from the query itself.
- The earlier figures (32/41/8/19/0 in the acceptance report; 5/26/4/12/53 in the 4 Dec audit)
  used other inputs and are withdrawn. The acceptance report's graph distances (47 "no path")
  came from an ID-mapping bug; only 8 of 100 have no path.

## 6. Other items: status

| Item | Status |
|---|---|
| H. `CONTRACT.md` defaults | Legitimate engineer documentation. It is **not** in the retrieval corpus (only code and config are indexed), so it does not affect the retrieval comparison. It can help the diagnosis stage on wrong-default config cases; disclose this, do not hide it. |
| G. 85 of 100 one-line gold fixes | Kept; patches are not padded. Incident-only retrieval is now the hard part (45 cases with no shared token). Disclose. |
| I. Leakage and near-duplicates | Re-run 4 Dec on all 152: pass. The incident-only query removes test and stack hints. |
| D. Challenge-tag shortfalls (13 of 21) | Not fixed. Needs new cases; awaits approval (§7). |
| E/F. Abstention and infrastructure controls too easy | Not fixed. Rewriting controls changes the frozen population; awaits approval (§7). |

## 7. Decisions for Ruhan

1. Add genuinely missing-evidence and access-boundary cases (v1.1), or report v1 with 0 of each.
2. Rebuild the 20 controls and add tag-gap cases (re-freeze), or keep v1 and disclose.
3. Approve the freeze of v1 with the corrections above.
