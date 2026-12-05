# ruff: noqa: E501
"""Retrieval modernization (P5-S08): dense retrieval (RET-E) and RRF fusion arms (RET-LE, RET-LG,
RET-LGE), registered into `traceforge.retrieval_bench` through `bench_plugin` (CLI `--plugin
traceforge.retrieval_next.bench_plugin`). Nothing in the product path imports this package and it
edits no RC1-fingerprinted file. Zero LLM / provider calls: embeddings come from a local Ollama."""

from traceforge.retrieval.corpus_a4 import enable as _enable_a4_corpus

_enable_a4_corpus()  # A4 corpus behaviour (TOML values, cross-service keys); RC1 path unaffected
