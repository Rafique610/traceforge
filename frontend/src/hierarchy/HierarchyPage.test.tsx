import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mockRoutes } from '../test-utils'
import { FIXTURE } from './fixture'
import { HierarchyPage } from './HierarchyPage'

beforeEach(() => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null) // jsdom has no 2D canvas; the scene skips drawing
  vi.stubGlobal('matchMedia', () => ({ matches: true })) // reduced motion: transitions finish at once
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('HierarchyPage', () => {
  it('loads the snapshot, selects a node from search and inspects it', async () => {
    const f = mockRoutes({ 'GET /insights/hierarchy': FIXTURE })
    render(<HierarchyPage incident={null} node={null} />)
    expect(await screen.findByLabelText('Find a node')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Find a node'), 'price')
    await userEvent.click(await screen.findByRole('option', { name: /price/ }))
    const insp = await screen.findByRole('complementary', { name: 'Node inspector' })
    expect(insp).toHaveTextContent('price')
    expect(insp).toHaveTextContent('Callers')
    expect(insp).toHaveTextContent('quote')
    expect(insp).toHaveTextContent('Reads configuration')
    expect(insp).toHaveTextContent('tax_rate')
    expect(f).toHaveBeenCalledTimes(1) // nothing but the snapshot was fetched
  })

  it('the 2D button is disabled with a reason until a layer is selected, then opens the layer and returns', async () => {
    mockRoutes({ 'GET /insights/hierarchy': FIXTURE })
    render(<HierarchyPage incident={null} node={null} />)
    const btn = await screen.findByRole('button', { name: /Open layer in 2D/ })
    expect(btn).toBeDisabled()
    expect(btn).toHaveAttribute('title', expect.stringMatching(/Select a layer first/))
    await userEvent.click(screen.getByRole('button', { name: /4 File/ }))
    const open = screen.getByRole('button', { name: /Open “File” in 2D/ })
    expect(open).toBeEnabled()
    await userEvent.click(open)
    const region = await screen.findByRole('region', { name: /Layer 4: File, 2D view/ }, { timeout: 2000 })
    expect(region).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /file plans.py/ })).toBeInTheDocument()
    // selection made in 2D is shared with the inspector
    await userEvent.click(screen.getByRole('button', { name: /file api.py/ }))
    expect(screen.getByRole('complementary', { name: 'Node inspector' })).toHaveTextContent('billing/api.py')
    await userEvent.click(screen.getByRole('button', { name: /Back to 3D/ }))
    await waitFor(() => expect(screen.queryByRole('region', { name: /2D view/ })).not.toBeInTheDocument())
    expect(screen.getByRole('complementary', { name: 'Node inspector' })).toHaveTextContent('api.py')
  })

  it('draws a saved investigation on the hierarchy without calling anything but GETs', async () => {
    const f = mockRoutes({
      'GET /insights/hierarchy': FIXTURE,
      'GET /incidents/abc12345/report': {
        header: { incident_id: 'abc12345', state: 'VERIFIED', case_id: 'c', service: 'billing', base_sha: null, origin: 'lab_case', created_at: '' },
        root_cause: { status: 'SUPPORTED', cause_class: 'config', target: 'billing/plans.py::Plan.price', evidence_ids: [] },
        patch: { sha256: 'x', paths: ['lab/billing/plans.py'], diff: '', signature_changed: false, impact: [] },
      },
      'GET /incidents/abc12345/events': [],
      'GET /incidents/abc12345/permissions': [],
    })
    render(<HierarchyPage incident="abc12345" node="file:billing/plans.py" />)
    expect(await screen.findByLabelText('Legend: what the colours mean')).toBeInTheDocument()
    const insp = await screen.findByRole('complementary', { name: 'Node inspector' })
    expect(insp).toHaveTextContent('Investigation references')
    expect(insp).toHaveTextContent('the patch passed the recorded verification')
    for (const c of f.mock.calls) expect((c[1] as RequestInit | undefined)?.method ?? 'GET').toBe('GET')
  })

  it('reports a failed load honestly', async () => {
    mockRoutes({})
    render(<HierarchyPage incident={null} node={null} />)
    expect(await screen.findByText(/Could not load the hierarchy snapshot/)).toBeInTheDocument()
  })
})
