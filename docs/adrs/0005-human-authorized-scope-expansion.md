# ADR 0005: Human-authorized scope expansion (permission requests)

**Status:** ACCEPTED as an opt-in mode (6 Dec 2026, owner instruction in the final completion sprint). The default remains the strict RC1 behaviour.
**Code:** `backend/traceforge/agent/permissions.py`, `backend/traceforge/permission_api.py`, `frontend/src/review/PermissionPanel.tsx`; the flag is `TRACEFORGE_PERMISSIONS` (`off` | `ui` | `policy:approve_safe` | `policy:reject_all`).
**Does not change:** the RC1 code fingerprint (every change wraps fingerprinted functions from outside), patch limits (2 files, 60 changed lines), test-file and test-literal protection, hidden-test isolation, sandbox verification, or the hash-bound patch review.

## Context

The strict v5 rules turn two kinds of possibly legitimate repairs into silent failures:

1. **Grounding.** `tools.validate_diagnosis` and `handoff.validate_target` reject a configuration key that no evidence item names. Incidents describe symptoms, not key names. In G1, 23 of 106 ordinary cases ended as an abstention after such a rejection. In 20 of them the rejected key was the gold key (`results/a4_ledger/revised/accuracy_audit.json`).
2. **Patch scope.** `repair/scope.py` rejects an edit outside the diagnosed function or key, for example a TOML default that does not repeat the key's environment-variable name.

Accepting these automatically (`retrieved_config` grounding, G1+cfg) raised verified repairs from 51 to 59 of 106 but lowered control accuracy from 16 to 11 of 26. The system cannot tell, on its own, whether a key it found by retrieval is the cause.

## Decision

Replace each rejection with a **permission request** when, and only when, the system can justify the target itself. The engineer decides.

| Point | Raised when | Never raised when |
|---|---|---|
| Grounding (`config_key`) | the diagnosis fails only the "key in no evidence item" rule, and the key was retrieved from the repository snapshot (a config hit in the context) on a permitted path of the incident's service | the key was not retrieved, sits in another service, or the diagnosis also fails another check (stays a strict rejection, recorded as `blocked`) |
| Patch scope (`file_write`) | a patch that passed the patch policy edits a permitted, non-test file of the service outside the diagnosed target | the file is a test, `conftest.py`, outside the service, or an earlier request was rejected |

A request carries: the files and key, read or write, the reason (the model's rationale), the cited evidence, the intended change (for a file write, the exact unified diff), the code that reads the setting, safety notes, and a **binding**: the SHA-256 of each file, or of the proposed new file content.

- **Approve** grants exactly that key (its declaring files) or that file content. A different content for the same file raises a new request.
- **Reject**, or no answer within 15 minutes, stops the path. The diagnosis abstains with `authorization_rejected`, or the repair proposes no further patch. Nothing is written.
- **Storage** is the insert-only audit trail: `permission_requested`, `permission_decided` and `permission_expired` events. A decision must quote the request hash it was shown; a changed or already-decided request answers 409.
- **UI:** a permission panel in the investigation workspace, and a counter on the notification bell that links to the incident. The public showcase is read-only (403 on every write).

## Evaluation rules

- No human raters exist for this project, so evaluation runs resolve requests with a **declared policy that never reads gold labels**:
  - `approve_safe` approves every request the system raised (every raised request already passed the deterministic checks above);
  - `reject_all` rejects every request.
- A rejected request stops the path deterministically and modifies nothing. Its outcome is therefore computable from the `approve_safe` run's own records without further model calls: diagnosis-stage request → abstained; patch-stage request → not verified.
- A repair counts as verified only if it passes the reproducer, the visible and hidden tests, and the patch limits and safety checks, exactly as before. Approval alone never counts.
- Permission requests, approvals, rejections and blocked attempts are reported separately from repair accuracy.

## Consequences

- With the flag off, or with no broker in the current context, behaviour and the RC1 fingerprint are unchanged.
- `approve_safe` is an upper bound on what an engineer who approves every justified request would get. A real reviewer would reject some requests: the controls show which ones should have been rejected.
