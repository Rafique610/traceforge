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
const RC2 = {
  full_rc2: { cases: 132, ordinary: 106, ordinary_verified: 85, ordinary_verified_final_run_rc1: 67, gained_vs_final: ['a', 'b'], lost_vs_final: ['c'], wilson95_verified_fraction: [0.716, 0.867], controls: 26, controls_diagnosis_correct: 16, controls_diagnosis_correct_final_run: 16, caveat: 'not held-out' },
  replicates_rc2: { cases_with_three_runs: 20, ordinary_cases: 13, verified_per_run: { 0: 10, 1: 11, 2: 10 }, cases_verified_in_3_of_3: 10, cases_changing_status_between_runs: 1 },
  dev_split_rc2: { cases: 12, ordinary: 11, ordinary_verified: 10, controls: 1, controls_diagnosis_correct: 1 },
  d6_round2: { outputs: 15, trust: { n: 15, exact: 0.867, cohen_kappa: 0.727, bootstrap95: [0.359, 1] }, criteria: { correctness: { n: 14, exact: 0.786, within_1: 1, quadratic_weighted_kappa: 0.826 } }, note: 'small sample' },
}
const EXP = { dataset: 'TF-A4 test', conditions: [cond('G1', 51), cond('G0', 56), cond('L1', 55), cond('L0', 53), cond('G1+cfg+declscope+recov', 67), cond('RC2', 85)], rc2_targeted: RC2 }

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
    expect(kpi('bench')).toHaveTextContent('85/106')
    expect(kpi('bench')).toHaveTextContent('67/106')
    expect(kpi('bench')).toHaveTextContent('51/106')
  })

  it('shows the final RC2 versus frozen RC1 results, repeatability, dev split and D6 agreement', async () => {
    routes()
    render(<Dashboard />)
    const fr = await screen.findByTestId('final-results')
    expect(screen.getByTestId('fr-rc2')).toHaveTextContent('85/106')
    expect(screen.getByTestId('fr-rc2')).toHaveTextContent('80.2%')
    expect(screen.getByTestId('fr-rc1')).toHaveTextContent('67/106')
    expect(screen.getByTestId('fr-rc1')).toHaveTextContent('63.2%')
    expect(fr).toHaveTextContent('10, 11, 10')
    expect(fr).toHaveTextContent('10/11')
    expect(fr).toHaveTextContent('0.73')
  })

  it('draws benchmark bars from the results snapshot and lists recent events', async () => {
    routes()
    render(<Dashboard />)
    const bars = await screen.findByRole('list', { name: 'Verified repair rate by condition' })
    expect(bars.querySelectorAll('[role=listitem]')).toHaveLength(6)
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
