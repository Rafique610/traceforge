import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { json } from '../test-utils'
import { GuidancePanel } from './GuidancePanel'

afterEach(() => vi.unstubAllGlobals())
const G = { id: 'g1', incident_id: 'i1', kind: 'constraint', text: 'Do not modify this module.', created_at: '2026-01-01T00:00:00Z', consumed: false }

function setup(post: () => Promise<unknown>, list: unknown[] = []) {
  const fn = vi.fn((_url: string, init?: RequestInit) => (init?.method === 'POST' ? post() : json(list)))
  vi.stubGlobal('fetch', fn)
  return fn
}
const props = { incidentId: 'i1', canReinvestigate: false, reinvestigateHint: 'only from CREATED', investigating: false, onReinvestigate: () => {} }

describe('GuidancePanel', () => {
  it('lists previous guidance with its consumed state', async () => {
    setup(() => json(G), [{ ...G, consumed: true }])
    render(<GuidancePanel {...props} />)
    expect(await screen.findByText('used by agent')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Re-investigate with guidance' })).toBeDisabled()
  })

  it('posts kind and text from a quick-insert example', async () => {
    const fn = setup(() => json(G, 201))
    render(<GuidancePanel {...props} />)
    await screen.findByText(/No guidance yet/)
    await userEvent.click(screen.getByRole('radio', { name: 'Constraint' }))
    await userEvent.click(screen.getByRole('button', { name: 'Do not modify this module.' }))
    await userEvent.click(screen.getByRole('button', { name: 'Add constraint' }))
    const post = fn.mock.calls.find(([, i]) => (i as RequestInit)?.method === 'POST')!
    expect(post[0]).toBe('/api/incidents/i1/guidance')
    expect(JSON.parse((post[1] as RequestInit).body as string)).toEqual({ kind: 'constraint', text: 'Do not modify this module.' })
    expect(await screen.findByText('not yet used')).toBeInTheDocument()
  })

  it('shows the read-only showcase notice on 403', async () => {
    setup(() => json({ detail: 'Showcase mode is read-only.' }, 403))
    render(<GuidancePanel {...props} />)
    await userEvent.type(screen.getByLabelText('Guidance for the agent'), 'hi')
    await userEvent.click(screen.getByRole('button', { name: 'Add hint' }))
    expect(await screen.findByText('Read-only public showcase: actions are disabled on this deployment')).toBeInTheDocument()
  })
})
