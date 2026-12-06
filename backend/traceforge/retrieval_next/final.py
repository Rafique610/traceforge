# ruff: noqa: E501
"""Final A4 retrieval architecture (ADR 0004 §4.2), led and built by Ruhan on 5 Dec 2026
(Rafique's implementation was not delivered). Local only, no LLM, no API.

Pipeline, stage by stage (signals are extracted by scripts/tfa4_hybrid_features.py):

1. Semantic Anchor Discovery. The incident + logs (never the long test output, which dilutes the
   vector: ANALYSIS.md finding 3) are embedded (jina-embeddings-v2-base-code) and the top
   SEM_ANCHORS code/config symbols become *anchors* with strength = cosine. Evidence anchors
   (stack frames, failing tests -> covered code, routes, config keys; `anchors.build_query`) are
   added when the evidence has them (condition A).
2. Graph-Guided Retrieval (always on). Bounded best-first walks from every anchor over call,
   config-binding, import, service and test edges (`pure_graph.walk`): evidence anchors up to 3
   hops, semantic anchors up to 2. Signals `gs` (evidence anchors) and `ga` (semantic anchors).
3. Hierarchical Retrieval. Candidates are grouped repository -> service -> file. A file's score is
   its best candidate's stage-score; only the top `files` files survive (pruning rule), except
   candidates reached from an evidence anchor, which are never pruned. Candidates outside the
   case's service (other than shared config) get a fixed penalty.
4. Evidence-Based Ranking. score = w_cos*cos + w_gs*gs + w_ga*ga [+ w_bm25*bm25] + w_file*file,
   each signal max-normalised per query. The BM25 term is the open ablation (ADR 0004 §4.2;
   decided on the dev split only, docs/plans/a4-retrieval-protocol.md item 3).
5. Diagnosis / Abstention. `decide()`: request access when the snapshot lists refused paths;
   report a runtime dependency when the logs show an infrastructure failure signature on a
   non-INFO line, there is no application frame, and (in A) no visible test fails in-process; abstain when the test output is given (condition A) and no visible test
   fails; abstain when max cosine is below `tau` with no evidence anchor (tau = 0 after the dev
   check: cosine does not separate controls from fault cases). Threshold and weights are fixed on the dev split, never on test cases.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SIGNALS = ("cos", "gs", "ga", "bm25")


@dataclass(frozen=True)
class Config:
    w: dict = field(default_factory=lambda: {"cos": 1.0, "gs": 1.0, "ga": 0.5, "bm25": 0.0})
    w_file: float = 0.3
    files: int = 15
    off_service: float = 0.2
    tau: float = 0.0

    def label(self) -> str:
        w = ",".join(f"{k}={v:g}" for k, v in self.w.items())
        return (
            f"{w};file={self.w_file:g};files={self.files};off={self.off_service:g};tau={self.tau:g}"
        )


def _val(x):
    return None if x is None else (x[0] if isinstance(x, list) else x)


def _norm(cands: dict, sig: str) -> dict[str, float]:
    vals = {h: _val(r.get(sig)) for h, r in cands.items()}
    vals = {h: v for h, v in vals.items() if v is not None}
    if not vals:
        return {}
    lo = min(vals.values()) if sig == "cos" else 0.0
    hi = max(vals.values())
    span = hi - lo
    return {h: ((v - lo) / span if span > 0 else 1.0) for h, v in vals.items()}


def file_key(h: str, path: str) -> str:
    return path if h.startswith("sym:") and path else h


def rank(cond_rec: dict, service: str, cfg: Config, k: int = 10) -> tuple[list[str], list[float]]:
    cands = {h: r for h, r in cond_rec["cands"].items() if r.get("kind") != "test"}
    n = {s: _norm(cands, s) for s in SIGNALS if cfg.w.get(s)}
    stage: dict[str, float] = {}
    for h, r in cands.items():
        s = sum(cfg.w[sig] * n[sig].get(h, 0.0) for sig in n)
        path = r.get("path") or ""
        if path.startswith("lab/") and not path.startswith(f"lab/{service}/"):
            s -= cfg.off_service
        stage[h] = s
    best: dict[str, float] = {}
    for h, s in stage.items():
        f = file_key(h, cands[h].get("path", ""))
        best[f] = max(best.get(f, -1e9), s)
    keep = set(sorted(best, key=lambda f: (-best[f], f))[: cfg.files])
    top = max(best.values()) if best else 1.0
    final = {}
    for h, s in stage.items():
        f = file_key(h, cands[h].get("path", ""))
        if f not in keep and cands[h].get("gs") is None:
            continue
        final[h] = s + cfg.w_file * (best[f] / top if top > 0 else 0.0)
    order = sorted(final, key=lambda h: (-round(final[h], 12), h))[:k]
    return order, [round(final[h], 6) for h in order]


INFRA = re.compile(
    r"(ConnectionError|ConnectionRefused|Connection refused|OperationalError|AuthenticationError|"
    r"OutOfMemoryError|OOM command not allowed|READONLY|ReadOnlyError|read-only transaction|"
    r"Name or service not known|Temporary failure in name resolution|could not translate host|"
    r"password authentication failed|NOAUTH|WRONGPASS|does not allow connections|TimeoutError|"
    r"server closed the connection)",
    re.I,
)


def _infra_failure(logs: str) -> bool:
    """An infrastructure signature on a line that is not INFO/DEBUG (a retried-and-recovered
    connection blip is logged at INFO and is not a runtime failure; revised on dev case dev-03)."""
    for line in (logs or "").splitlines():
        if INFRA.search(line) and not line.lstrip().startswith(("INFO", "DEBUG")):
            return True
    return False


@dataclass(frozen=True)
class Decision:
    action: str  # answer | request_access | runtime_dependency | abstain
    reason: str
    paths: tuple[str, ...] = ()


def decide(rec: dict, cond: str, logs: str, failing_tests: int, cfg: Config) -> Decision:
    c = rec["conds"][cond]
    acc = rec.get("access")
    if acc:
        paths = tuple(sorted(acc.get("denied", [])))
        return Decision("request_access", "snapshot refuses read access to evidence", paths)
    if (
        _infra_failure(logs)
        and "trace" not in c["anchor_sources"]
        and not (cond == "A" and failing_tests)
    ):
        return Decision(
            "runtime_dependency", "logs show an infrastructure failure, no application frame"
        )
    if cond == "A" and failing_tests == 0:
        return Decision(
            "abstain", "the visible tests pass: no reproducible application failure to localize"
        )
    if c["max_cos"] < cfg.tau and c["n_struct_anchors"] == 0:
        return Decision("abstain", f"max cosine {c['max_cos']:.3f} < tau and no evidence anchor")
    return Decision("answer", "")
