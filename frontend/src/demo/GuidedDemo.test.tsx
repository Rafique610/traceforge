import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { parseHash } from '../shared/router'
import { mockRoutes } from '../test-utils'
import { errorLocation, GuidedDemo } from './GuidedDemo'

afterEach(() => vi.unstubAllGlobals())

const CASE = {
  case_id: 'tfa4-086', incident_id: 'inc-1', why: 'verified configuration fix', service: 'worker', title: 'Confirmations fail',
  incident_text: 'Confirmations fail', logs: 'ERROR worker.queue job failed', stack_trace: '', difficulty: 'hard', challenge_tags: [],
  fault_family: 'retry', recorded: true, run: { condition: 'G1', provider: 'baseten', model: 'm', started_at: '', tokens_in: 1, tokens_out: 1, latency_ms: 1 },
  outcome: 'TEST_VERIFIED_IN_LAB', diagnosis_class: 'configuration',
  ground_truth: { cause_class: 'configuration', gold_files: [], gold_symbols: [], gold_config_keys: [], dependency_path: ['loop', 'max_retries'], distance: 1 },
}

describe('GuidedDemo', () => {
  it('routes demo hashes with case and step', () => {
    expect(parseHash('#/demo')).toEqual({ name: 'demo', caseId: null, step: 0 })
    expect(parseHash('#/demo/tfa4-086?step=3')).toEqual({ name: 'demo', caseId: 'tfa4-086', step: 3 })
  })

  it('lists recorded cases labelled as recorded', async () => {
    mockRoutes({ 'GET /insights/demo-cases': [CASE], 'GET /insights/system': { model_calls_enabled: false } })
    render(<GuidedDemo caseId={null} step={0} />)
    expect(await screen.findByText('Confirmations fail')).toBeInTheDocument()
    expect(screen.getByText('Recorded')).toBeInTheDocument()
    expect(screen.getByText(/Live investigations are disabled/)).toBeInTheDocument()
  })

  it('reports a missing recorded incident instead of inventing one', async () => {
    mockRoutes({ 'GET /insights/demo-cases': [CASE], 'GET /insights/system': {} })
    render(<GuidedDemo caseId="tfa4-086" step={0} />)
    expect(await screen.findByText(/Could not load the recorded investigation/)).toBeInTheDocument()
  })

  it('derives the error location from the stack trace, else the logger', () => {
    expect(errorLocation({ ...CASE, stack_trace: 'File "a.py", line 3, in f\nFile "b.py", line 9, in g' })).toBe('b.py:9 in g')
    expect(errorLocation(CASE)).toBe('logger worker.queue')
  })
})
