import { render, screen } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { expect, it, vi } from 'vitest'
import { HierarchyExplorer } from './HierarchyExplorer'

it('draws the real snapshot', async () => {
  const data = JSON.parse(readFileSync('../backend/traceforge/showcase_data/insights/hierarchy.json', 'utf-8'))
  const ctx = new Proxy({}, { get: (_t, k) => (k === 'measureText' ? () => ({ width: 10 }) : () => {}), set: () => true })
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(ctx as never)
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  const t0 = Date.now()
  render(<HierarchyExplorer data={data} overlay={null} />)
  await new Promise((r) => setTimeout(r, 500))
  console.log('ms', Date.now() - t0)
  expect(screen.getByLabelText('Find a node')).toBeInTheDocument()
}, 20000)
