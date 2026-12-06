import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { json } from '../test-utils'
import { ToastProvider } from '../shared/toast'
import { PermissionPanel, type PermissionRow } from './PermissionPanel'

afterEach(() => vi.unstubAllGlobals())
const SHA = 'b'.repeat(64)

const row = (over: Partial<PermissionRow> = {}): PermissionRow => ({
  request: {
    id: 'req-1',
    kind: 'config_key',
    action: 'write',
    service: 'billing',
    files: ['lab/billing/settings.py', 'lab/billing/defaults.toml'],
    config_key: 'billing.tax_rate',
    reason: 'tax_rate sits in the wrong TOML table',
    evidence: [{ id: 'EV-0002', kind: 'log', excerpt: 'tax=0.00' }],
    intended_change: 'Edit the value or declaration of billing.tax_rate in lab/billing/settings.py; no other file.',
    dependencies: ['function build_draft'],
    safety: ['The key is not named in the incident; it was found by retrieval.'],
    binding: {},
  },
  request_sha256: SHA,
  status: 'pending',
  requested_at: '2026-12-06T10:00:00Z',
  decision: null,
  ...over,
})

function mount(rows: PermissionRow[], post?: () => Promise<unknown>) {
  const f = vi.fn((_url: string, init?: RequestInit) => (init?.method === 'POST' ? (post ? post() : json({ status: 'approved' }, 201)) : json(rows)))
  vi.stubGlobal('fetch', f)
  const onChanged = vi.fn()
  render(
    <ToastProvider>
      <PermissionPanel incidentId="i1" events={[]} onChanged={onChanged} />
    </ToastProvider>,
  )
  return { f, onChanged }
}

describe('PermissionPanel', () => {
  it('renders nothing when there are no requests', async () => {
    const { f } = mount([])
    await waitFor(() => expect(f).toHaveBeenCalled())
    expect(screen.queryByRole('heading', { name: /Permission/ })).toBeNull()
  })

  it('shows the file, key, reason, evidence, safety and intended change of a pending request', async () => {
    mount([row()])
    expect(await screen.findByRole('heading', { name: /Permission required/ })).toBeInTheDocument()
    expect(screen.getByText('billing.tax_rate')).toBeInTheDocument()
    expect(screen.getByText('lab/billing/defaults.toml')).toBeInTheDocument()
    expect(screen.getByText('tax_rate sits in the wrong TOML table')).toBeInTheDocument()
    expect(screen.getByText('EV-0002')).toBeInTheDocument()
    expect(screen.getByText(/found by retrieval/)).toBeInTheDocument()
    expect(screen.getByText('function build_draft')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Approve this access/ })).toBeEnabled()
  })

  it('requires a reviewer and posts the decision bound to the request hash', async () => {
    const { f, onChanged } = mount([row()])
    await userEvent.click(await screen.findByRole('button', { name: /Approve this access/ }))
    expect(screen.getByRole('alert')).toHaveTextContent('Reviewer name is required')
    await userEvent.type(screen.getByLabelText(/Reviewer name/), 'Ana')
    await userEvent.click(screen.getByRole('button', { name: /Approve this access/ }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    const [url, init] = f.mock.calls.find((c) => (c[1] as RequestInit | undefined)?.method === 'POST') as [string, RequestInit]
    expect(url).toContain('/incidents/i1/permissions/req-1/decision')
    expect(JSON.parse(init.body as string)).toEqual({ decision: 'approve', request_sha256: SHA, reviewer: 'Ana', note: '' })
  })

  it('explains a rejection and offers no actions once decided', async () => {
    mount([row({ status: 'rejected', decision: { by: 'reviewer:Ana', note: 'not this key', at: '2026-12-06T10:01:00Z' } })])
    expect(await screen.findByText(/the file was not modified/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Approve/ })).toBeNull()
  })

  it('disables the actions on the read-only showcase', async () => {
    mount([row()], () => json({ detail: 'read-only' }, 403))
    await userEvent.type(await screen.findByLabelText(/Reviewer name/), 'Ana')
    await userEvent.click(screen.getByRole('button', { name: /Reject/ }))
    await waitFor(() => expect(screen.getByRole('button', { name: /Reject/ })).toBeDisabled())
  })
})
