import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockRoutes } from '../test-utils'
import { Dashboard } from './Dashboard'

afterEach(() => vi.unstubAllGlobals())

const TS = '2026-01-01T00:00:00Z'
const inc = (n: number, state: string) => ({
  id: `id-${n}0000000`, case_id: `tfa4-00${n}`, service: `svc-${n}`, symptom: `symptom ${n}\nmore`, source: 'lab_case', state,
  cause_class: null, base_sha: null, created_at: TS, updated_at: TS,
})
const SYS = {
  version: '0.1.0', env: 'showcase', showcase: true, db: 'up', incidents_by_state: { REVIEW_PENDING: 5, CREATED: 1 }, incidents_total: 6,
  model_calls_enabled: false, llm_provider: 'none', retrieval: 'hybrid', incidents_ever_reached: { VERIFIED: 3 }, reviews_by_decision: {},
  recent_events: [{ incident_id: 'id-10000000', event_type: 'transition', actor: 'agent', to_state: 'VERIFIED', created_at: TS }],
}
const cond = (id: string, n: number) => ({ id, label: id, cases: 132, verified: { n, of: 106, rate: n / 106 }, diagnosis: { n: 1, of: 106, rate: 0 }, recall10: { n: 1, of: 106, rate: 0 }, mrr: 0, abstained: 0, controls: null, tokens_in: 0, tokens_out: 0, requests: 0 })
const EXP = { dataset: 'TF-A4 test', conditions: [cond('G1', 51), cond('G0', 56), cond('L1', 55), cond('L0', 53)] }

function routes(over: Record<string, unknown> = {}) {
  return mockRoutes({
    'GET /insights/system': SYS,
    'GET /incidents?limit=6&offset=0': { items: [inc(1, 'REVIEW_PENDING'), inc(2, 'CREATED')], total: 6, limit: 6, offset: 0 },
    'GET /insights/experiments': EXP,
    'GET /insights/repository': { graph_stats: { nodes: 475, edges: 1008, python_files: 78 }, index: { live: null } },
    'GET /health': { status: 'ok', db: 'up', version: '0.1.0' },
    ...over,
  })
}
const kpi = (id: string) => screen.getByTestId(`kpi-${id}`)

describe('Dashboard', () => {
  it('takes every KPI from the API', async () => {
    routes()
    render(<Dashboard />)
    expect(await screen.findByText('symptom 1')).toBeInTheDocument()
    expect(kpi('total')).toHaveTextContent('6')
    expect(kpi('queue')).toHaveTextContent('5')
    expect(kpi('verified')).toHaveTextContent('3')
    await screen.findByRole('list', { name: 'Verified repair rate by condition' })
    expect(kpi('bench')).toHaveTextContent('51/106')
  })

  it('draws benchmark bars from the results snapshot and lists recent events', async () => {
    routes()
    render(<Dashboard />)
    const bars = await screen.findByRole('list', { name: 'Verified repair rate by condition' })
    expect(bars.querySelectorAll('[role=listitem]')).toHaveLength(4)
    expect(screen.getByText('Sandbox tests passed')).toBeInTheDocument()
    expect(screen.getByText('disabled on this deployment')).toBeInTheDocument()
  })

  it('shows an error with retry when counts cannot be loaded', async () => {
    routes({ 'GET /insights/system': undefined })
    render(<Dashboard />)
    expect(await screen.findByText(/Could not load incident counts/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
