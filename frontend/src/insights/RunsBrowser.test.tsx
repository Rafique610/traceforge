import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockRoutes } from '../test-utils'
import { RunsBrowser, condLabel, type ResultsData } from './RunsBrowser'

afterEach(() => vi.unstubAllGlobals())

const columns = ['case_id', 'cond', 'workload', 'replicate', 'category', 'status', 'failure', 'diagnosis_correct', 'diag_target', 'retrieval_rank', 'attempts', 'input_tokens', 'output_tokens', 'latency_ms']
const row = (id: string, cond: number, status: string, ok: boolean, failure: string | null = null, workload = 'test') =>
  [id, cond, workload, 0, 'ordinary', status, failure, ok, `lab/x/${id}.py::f`, 2, 1, 100, 50, 2500]
const DATA: ResultsData = {
  generated_at: '', source: 'ledger', columns,
  conditions: ['G1/hybrid/v5/incident_only/baseten:zai-org/GLM-5.3-Flash', 'L1/hybrid_graphoff/v5/incident_only/baseten:zai-org/GLM-5.3-Flash'],
  rows: [row('tfa4-001', 0, 'VERIFIED', true), row('tfa4-002', 0, 'FAILED', false, 'hidden_failed'), row('tfa4-001', 1, 'ABSTAINED', false, 'abstain:x'), row('tfa4-009', 0, 'VERIFIED', true, null, 'pilot')],
  cases: { 'tfa4-001': { service: 'shop_api', cause_class: 'application_code', gold_files: ['lab/shop_api/a.py'], challenge_tags: ['decoy'] } },
  counts: [], ledger_rows: 6, kept_rows: 4,
}

const tally = () => document.querySelector('.rb-tally')?.textContent ?? ''

describe('RunsBrowser', () => {
  it('names conditions readably', () => {
    expect(condLabel(DATA.conditions[1]).short).toBe('L1 +graphoff')
    expect(condLabel('G1/hybrid_declscope_multi_toml_perm-approve_safe/v5/incident_only/baseten:zai-org/GLM-5.3-Flash').short).toContain('declscope')
  })

  it('filters by condition, outcome and search, and the tally follows the filter', async () => {
    mockRoutes({ 'GET /insights/results': DATA })
    render(<RunsBrowser />)
    await screen.findByText('Reset filters')
    expect(tally()).toMatch(/^3 results/) // test workload only (pilot row hidden)
    await userEvent.selectOptions(screen.getByLabelText('Condition'), '0')
    expect(tally()).toMatch(/^2 result/)
    await userEvent.selectOptions(screen.getByLabelText('Outcome'), 'FAILED')
    expect(tally()).toMatch(/^1 result/)
    expect(screen.getByText('hidden_failed', { selector: 'td' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Reset filters' }))
    expect(tally()).toMatch(/^3 result/)
    await userEvent.type(screen.getByLabelText('Search'), 'nomatch')
    expect(screen.getByText(/No saved result matches/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Workload'), 'pilot')
    await userEvent.clear(screen.getByLabelText('Search'))
    expect(tally()).toMatch(/^1 result/)
  })

  it('opens a case and shows it across conditions', async () => {
    mockRoutes({ 'GET /insights/results': DATA })
    render(<RunsBrowser />)
    await userEvent.click((await screen.findAllByRole('button', { name: /tfa4-001/ }))[0])
    const d = screen.getByRole('region', { name: /tfa4-001/ })
    expect(within(d).getByText(/Service shop_api/)).toBeInTheDocument()
    expect(within(d).getByText(/Same case in every condition \(2\)/)).toBeInTheDocument()
    await userEvent.click(within(d).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('region', { name: /tfa4-001/ })).toBeNull()
  })
})
