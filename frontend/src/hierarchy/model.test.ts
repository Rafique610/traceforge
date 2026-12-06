import { describe, expect, it } from 'vitest'
import { project, pan, lerpCamera, fitDistance, clampCamera, type Camera } from './camera'
import { FIXTURE } from './fixture'
import { ancestors, buildIndex, buildOverlay, descendants, layoutNodes, search, topMark, visibleIds } from './model'

const idx = buildIndex(FIXTURE)

describe('hierarchy model', () => {
  it('indexes parents, children and links', () => {
    expect(idx.children.get('pkg:billing')).toHaveLength(2)
    expect(ancestors(idx, 'cfg:BILLING_TAX_RATE').map((n) => n.name)).toEqual(['lab', 'billing', 'billing/', 'plans.py', 'Plan', 'price'])
    expect(descendants(idx, 'file:billing/plans.py')).toHaveLength(3)
    expect(idx.incoming.get('sym:billing/plans.py::Plan.price')?.[0].type).toBe('calls')
  })

  it('collapsing a branch hides its descendants but keeps the node', () => {
    expect(visibleIds(idx, new Set()).size).toBe(FIXTURE.nodes.length)
    const v = visibleIds(idx, new Set(['file:billing/plans.py']))
    expect(v.has('file:billing/plans.py')).toBe(true)
    expect(v.has('sym:billing/plans.py::Plan')).toBe(false)
    expect(v.has('file:billing/api.py')).toBe(true)
  })

  it('lays out every visible node once, with distinct positions per layer', () => {
    const vis = visibleIds(idx, new Set())
    const pos = layoutNodes(idx, vis)
    expect(pos.size).toBe(vis.size)
    const seen = new Set<string>()
    for (const n of FIXTURE.nodes) {
      const p = pos.get(n.id)!
      const key = `${n.layer}:${p.x.toFixed(2)}:${p.z.toFixed(2)}`
      expect(seen.has(key)).toBe(false)
      seen.add(key)
    }
    // a parent sits among its children
    const kids = ['file:billing/plans.py', 'file:billing/api.py'].map((i) => pos.get(i)!.x)
    const par = pos.get('pkg:billing')!.x
    expect(par).toBeGreaterThanOrEqual(Math.min(...kids))
    expect(par).toBeLessThanOrEqual(Math.max(...kids))
  })

  it('searches names and paths, ignoring the root and short queries', () => {
    expect(search(idx, 'pl').map((n) => n.name)).toContain('Plan')
    expect(search(idx, 'p')).toEqual([])
    expect(search(idx, 'tax_rate')[0].id).toBe('cfg:BILLING_TAX_RATE')
  })

  it('overlay marks only what the saved run recorded and reports unmapped items', () => {
    const o = buildOverlay(idx, {
      hits: [
        { path: 'lab/billing/plans.py', kind: 'symbol', start_line: 11, end_line: 15, score: 0.9 },
        { path: 'lab/elsewhere/ghost.py', kind: 'symbol', start_line: 1, end_line: 2, score: 0.1 },
      ],
      target: 'billing/plans.py::Plan.price',
      patchPaths: ['lab/billing/plans.py'],
      permissionFiles: [],
      permissionKeys: ['billing.tax_rate'],
      verified: true,
    })
    expect(topMark(o, 'file:billing/plans.py')).toBe('verified')
    expect(o.marks.get('sym:billing/plans.py::Plan.price')?.has('retrieved')).toBe(true)
    expect(o.marks.get('sym:billing/plans.py::Plan.price')?.has('diagnosed')).toBe(true)
    expect(topMark(o, 'cfg:BILLING_TAX_RATE')).toBe('permission')
    expect(topMark(o, 'file:billing/api.py')).toBeNull()
    expect(o.unmapped.some((u) => u.includes('ghost.py'))).toBe(true)
    expect(topMark(null, 'repo')).toBeNull()
  })
})

describe('camera', () => {
  const cam: Camera = { yaw: 0, pitch: 0, dist: 10, tx: 0, ty: 0, tz: 0 }

  it('projects the target to the screen centre and nearer points larger', () => {
    const c = project(cam, [0, 0, 0], 800, 600)!
    expect(c.x).toBeCloseTo(400)
    expect(c.y).toBeCloseTo(300)
    const near = project(cam, [0, 0, 5], 800, 600)!
    expect(near.scale).toBeGreaterThan(c.scale)
    expect(project(cam, [0, 0, 11], 800, 600)).toBeNull() // behind the camera
  })

  it('looking straight down maps world x/z to the screen', () => {
    const top: Camera = { ...cam, pitch: Math.PI / 2 - 0.001 }
    const a = project(top, [1, 0, 0], 800, 600)!, b = project(top, [0, 0, 1], 800, 600)!
    expect(a.x).toBeGreaterThan(400)
    expect(Math.abs(a.y - 300)).toBeLessThan(1)
    expect(b.y).toBeGreaterThan(300) // +z is down the screen, as in the 2D layout
  })

  it('panning moves the target with the pointer and clamps zoom', () => {
    const p = pan(cam, 100, 0, 600)
    expect(p.tx).toBeLessThan(0) // drag right: the model follows, so the camera target moves left
    expect(clampCamera({ ...cam, dist: 1e6 }).dist).toBe(400)
    expect(clampCamera({ ...cam, pitch: 9 }).pitch).toBeLessThan(Math.PI / 2)
  })

  it('interpolates by the shortest way round and fits wide footprints further away', () => {
    const m = lerpCamera({ ...cam, yaw: 3 }, { ...cam, yaw: -3 }, 0.5)
    expect(Math.abs(Math.abs(m.yaw) - Math.PI)).toBeLessThan(0.2)
    expect(fitDistance(40, 10, 1.6)).toBeGreaterThan(fitDistance(10, 10, 1.6))
  })
})
