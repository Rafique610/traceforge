import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockRoutes } from '../test-utils'
import { ExecutionPanel, type ExecutionInfo } from './ExecutionPanel'

afterEach(() => vi.unstubAllGlobals())

const info = (over: Partial<ExecutionInfo> = {}): ExecutionInfo => ({
  incident_id: 'new1',
  kind: 'reinvestigation',
  origin_incident_id: 'orig1234-aaaa',
  reinvestigations: [],
  running: false,
  workspace: { exists: true, label: 'inv-new1', cleaned: false, files: 42, note: 'A disposable copy built from the dataset case for this execution only.' },
  protected: ['datasets/ (cases, gold labels)', 'lab/ (sources)'],
  can_reinvestigate: true,
  ...over,
})

describe('ExecutionPanel', () => {
  it('tells a saved run from a new execution and links the origin', async () => {
    mockRoutes({ 'GET /incidents/new1/execution': info() })
    render(<ExecutionPanel id="new1" />)
    expect(await screen.findByText('Reinvestigation (new execution)')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /investigation orig1234/ })).toHaveAttribute('href', '#/incidents/orig1234-aaaa')
    expect(screen.getByText(/Files inside belong to this execution/)).toBeInTheDocument()
  })

  it('a saved run offers no working copy and says nothing was generated now', async () => {
    mockRoutes({ 'GET /incidents/s1/execution': info({ incident_id: 's1', kind: 'saved_run', origin_incident_id: null, workspace: { exists: false, label: 'inv-s1', cleaned: false, files: 0, note: 'Only reinvestigations keep their working copy.' } }) })
    render(<ExecutionPanel id="s1" />)
    expect(await screen.findByText('Saved run')).toBeInTheDocument()
    expect(screen.getByText(/nothing here was generated now/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Browse files' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Delete working copy/ })).toBeNull()
  })

  it('browses the working copy through the files endpoint only', async () => {
    const f = mockRoutes({
      'GET /incidents/new1/execution': info(),
      'GET /incidents/new1/execution/files?path=': { path: '', type: 'dir', items: [{ name: 'billing', type: 'dir', size: null }] },
      'GET /incidents/new1/execution/files?path=billing': { path: 'billing', type: 'dir', items: [{ name: 'plans.py', type: 'file', size: 10 }] },
      'GET /incidents/new1/execution/files?path=billing%2Fplans.py': { path: 'billing/plans.py', type: 'file', content: 'TAX = 0.2\n' },
    })
    render(<ExecutionPanel id="new1" />)
    await userEvent.click(await screen.findByRole('button', { name: 'Browse files' }))
    await userEvent.click(await screen.findByRole('button', { name: /billing/ }))
    await userEvent.click(await screen.findByRole('button', { name: /plans.py/ }))
    expect(await screen.findByLabelText('Contents of billing/plans.py')).toHaveTextContent('TAX = 0.2')
    for (const c of f.mock.calls) expect((c[1] as RequestInit | undefined)?.method ?? 'GET').toBe('GET')
  })

  it('deleting needs a confirmation naming what is and is not removed', async () => {
    const f = vi.fn((url: string, init?: RequestInit) => {
      const path = url.replace(/^\/api/, '')
      const body = init?.method === 'DELETE' ? { removed: true, label: 'inv-new1' } : path === '/incidents/new1/execution' ? info() : {}
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })
    })
    vi.stubGlobal('fetch', f)
    render(<ExecutionPanel id="new1" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Delete working copy' }))
    expect(screen.getByRole('alertdialog')).toHaveTextContent(/dataset, the lab sources and earlier investigations are not touched/)
    expect(f.mock.calls.some(([, i]) => (i as RequestInit | undefined)?.method === 'DELETE')).toBe(false)
    const dialog = screen.getByRole('alertdialog')
    fireEvent.click(dialog.querySelector('button.solid') as HTMLElement)
    await waitFor(() => expect(f).toHaveBeenCalledWith('/api/incidents/new1/execution', { method: 'DELETE' }))
  })

  it('shows nothing misleading when the server has no execution endpoint', async () => {
    mockRoutes({})
    render(<ExecutionPanel id="x" />)
    expect(await screen.findByText(/not available on this server/)).toBeInTheDocument()
  })
})
