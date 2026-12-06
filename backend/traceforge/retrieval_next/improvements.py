# ruff: noqa: E501
"""Candidate improvements to the final hybrid (docs/research/hybrid-improvements-preregistration.md).

The evaluated hybrid (`final.rank`) is untouched. `rank_plus` reproduces it exactly when both
options are off (tested), and adds two isolated, switchable stages:

- Config-aware propagation (CFG): on the stage scores, before hierarchical pruning,
      s(key)    += lam * max over readers r of s(r)
      s(reader) += mu  * s(key)              (both computed from the pre-propagation scores)
  `readers[key]` = symbols with a reads_config edge into the key (graph), cached per snapshot.
- Reranking (RR): the top `rr_k` of the result are reordered by
      alpha * norm(rerank score) + (1 - alpha) * norm(final score)
  using precomputed cross-encoder scores (`rr_scores[hit]`); items without a score keep base order.
"""

from __future__ import annotations

from dataclasses import dataclass

from traceforge.retrieval_next.final import SIGNALS, Config, _norm, file_key


@dataclass(frozen=True)
class Plus:
    lam: float = 0.0
    mu: float = 0.0
    alpha: float = 0.0  # 0 = no reranking
    rr_k: int = 30

    def label(self) -> str:
        return f"lam={self.lam:g};mu={self.mu:g};alpha={self.alpha:g};rr_k={self.rr_k}"


def _stage(cands: dict, service: str, cfg: Config) -> dict[str, float]:
    n = {s: _norm(cands, s) for s in SIGNALS if cfg.w.get(s)}
    stage: dict[str, float] = {}
    for h, r in cands.items():
        s = sum(cfg.w[sig] * n[sig].get(h, 0.0) for sig in n)
        path = r.get("path") or ""
        if path.startswith("lab/") and not path.startswith(f"lab/{service}/"):
            s -= cfg.off_service
        stage[h] = s
    return stage


def propagate(
    stage: dict[str, float], readers: dict[str, list[str]], lam: float, mu: float
) -> dict[str, float]:
    if not lam and not mu:
        return stage
    out = dict(stage)
    for key, rs in readers.items():
        if key not in stage:
            continue
        rv = [stage[r] for r in rs if r in stage]
        if rv and lam:
            out[key] += lam * max(rv)
        if mu:
            for r in rs:
                if r in stage:
                    out[r] += mu * stage[key]
    return out


def rank_plus(cond_rec: dict, service: str, cfg: Config, plus: Plus = Plus(),
              readers: dict | None = None, rr_scores: dict | None = None, k: int = 10) -> tuple[list[str], list[float]]:  # fmt: skip
    cands = {h: r for h, r in cond_rec["cands"].items() if r.get("kind") != "test"}
    stage = propagate(_stage(cands, service, cfg), readers or {}, plus.lam, plus.mu)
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
    order = sorted(final, key=lambda h: (-round(final[h], 12), h))
    if plus.alpha and rr_scores:
        head, tail = order[: plus.rr_k], order[plus.rr_k :]
        b = {h: final[h] for h in head}
        r = {h: rr_scores[h] for h in head if h in rr_scores}
        if r:

            def mm(d):
                lo, hi = min(d.values()), max(d.values())
                return {h: (v - lo) / (hi - lo) if hi > lo else 1.0 for h, v in d.items()}

            nb, nr = mm(b), mm(r)
            comb = {h: plus.alpha * nr.get(h, 0.0) + (1 - plus.alpha) * nb[h] for h in head}
            head = sorted(head, key=lambda h: (-round(comb[h], 12), h))
            final = {
                **{h: comb[h] + 10.0 for h in head},
                **{h: final[h] for h in tail},
            }  # keep head above tail
            order = head + tail
    order = order[:k]
    return order, [round(final[h], 6) for h in order]
