import type { HData } from './model'

/** A tiny hierarchy for tests: lab > billing > billing/ > file > class > method > config key. */
export const FIXTURE: HData = {
  layers: ['repository', 'service', 'package', 'file', 'class', 'function', 'variable'].map((key, index) => ({ index, key, label: key[0].toUpperCase() + key.slice(1) })),
  nodes: [
    { id: 'repo', layer: 0, kind: 'repository', name: 'lab', parent: null },
    { id: 'svc:billing', layer: 1, kind: 'service', name: 'billing', parent: 'repo' },
    { id: 'pkg:billing', layer: 2, kind: 'package', name: 'billing/', parent: 'svc:billing' },
    { id: 'file:billing/plans.py', layer: 3, kind: 'file', name: 'plans.py', parent: 'pkg:billing', path: 'billing/plans.py', start: 1, end: 40 },
    { id: 'file:billing/api.py', layer: 3, kind: 'file', name: 'api.py', parent: 'pkg:billing', path: 'billing/api.py', start: 1, end: 30 },
    { id: 'sym:billing/plans.py::Plan', layer: 4, kind: 'class', name: 'Plan', parent: 'file:billing/plans.py', path: 'billing/plans.py', start: 3, end: 30 },
    { id: 'sym:billing/plans.py::Plan.price', layer: 5, kind: 'method', name: 'price', parent: 'sym:billing/plans.py::Plan', path: 'billing/plans.py', start: 10, end: 20 },
    { id: 'sym:billing/api.py::quote', layer: 5, kind: 'function', name: 'quote', parent: 'file:billing/api.py', path: 'billing/api.py', start: 5, end: 12 },
    { id: 'cfg:BILLING_TAX_RATE', layer: 6, kind: 'config_key', name: 'tax_rate', parent: 'sym:billing/plans.py::Plan.price', path: 'billing/plans.py', start: 12, end: 12 },
  ],
  links: [
    { source: 'sym:billing/api.py::quote', target: 'sym:billing/plans.py::Plan.price', type: 'calls' },
    { source: 'sym:billing/plans.py::Plan.price', target: 'cfg:BILLING_TAX_RATE', type: 'reads_config' },
  ],
  stats: { by_layer: { repository: 1, service: 1, package: 1, file: 2, class: 1, function: 2, variable: 1 }, links: 2, excluded: { test_nodes: 0, test_files: 0 }, graph_content_hash: 'a'.repeat(64) },
  path_prefix: 'lab/',
  source: 'test fixture',
  generated_at: '2026-12-06T00:00:00Z',
}
