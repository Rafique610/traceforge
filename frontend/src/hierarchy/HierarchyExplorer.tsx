import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Icon } from '../shared/ui'
import type { Camera } from './camera'
import { Inspector } from './Inspector'
import { Layer2D, MARK_FILL } from './Layer2D'
import { type HData, type Overlay, ancestors, buildIndex, layoutNodes, search, visibleIds } from './model'
import { Scene3D, type SceneHandle } from './Scene3D'

const reduced = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/** rAF tween 0..1 over `ms`; resolves at the end (immediately when motion is reduced). */
function tween(ms: number, fn: (t: number) => void): Promise<void> {
  if (ms <= 0 || reduced() || typeof requestAnimationFrame === 'undefined') {
    fn(1)
    return Promise.resolve()
  }
  return new Promise((res) => {
    const t0 = performance.now()
    const step = (now: number) => {
      const t = Math.min(1, (now - t0) / ms)
      fn(t * t * (3 - 2 * t))
      if (t < 1) requestAnimationFrame(step)
      else res()
    }
    requestAnimationFrame(step)
  })
}

const LEGEND: [string, string][] = [
  ['retrieved', 'Retrieved by the saved run'],
  ['diagnosed', 'Diagnosed target'],
  ['permission', 'Permission request names it'],
  ['patched', 'Edited by the proposed patch'],
  ['verified', 'Patched and verified'],
]

/**
 * Layered repository hierarchy: seven planes (Repository → Service → Package → File → Class → Function →
 * Variable / config key) drawn from the code graph. The 3D canvas and the 2D layer view read the same
 * index and layout, and share selection, collapsed branches and the camera, so switching never loses state.
 */
export function HierarchyExplorer({ data, overlay, initialNode }: { data: HData; overlay: Overlay | null; initialNode?: string | null }) {
  const idx = useMemo(() => buildIndex(data), [data])
  const [collapsed, setCollapsed] = useState<ReadonlySet<string>>(new Set())
  const vis = useMemo(() => visibleIds(idx, collapsed), [idx, collapsed])
  const pos = useMemo(() => layoutNodes(idx, vis), [idx, vis])
  const [selected, setSelected] = useState<string | null>(initialNode && idx.byId.has(initialNode) ? initialNode : null)
  const [layer, setLayer] = useState<number | null>(selected ? (idx.byId.get(selected)?.layer ?? null) : null)
  const [mode, setMode] = useState<'3d' | '2d'>('3d')
  const [busy, setBusy] = useState(false)
  const [fade, setFade] = useState(0)
  const [leaving, setLeaving] = useState(false)
  const [q, setQ] = useState('')
  const scene = useRef<SceneHandle>(null)
  const saved = useRef<Camera | null>(null)
  const maxLayer = data.layers.length - 1
  const hits = useMemo(() => search(idx, q), [idx, q])

  const select = useCallback(
    (id: string | null) => {
      setSelected(id)
      if (id) setLayer(idx.byId.get(id)?.layer ?? null)
    },
    [idx],
  )

  const reveal = useCallback(
    (id: string) => {
      // expanding the ancestors makes a searched or linked node visible
      const anc = ancestors(idx, id).map((n) => n.id)
      setCollapsed((c) => (anc.some((a) => c.has(a)) ? new Set([...c].filter((x) => !anc.includes(x))) : c))
    },
    [idx],
  )

  const pick = useCallback(
    (id: string) => {
      reveal(id)
      select(id)
      setTimeout(() => scene.current?.focusNode(id), 30)
    },
    [reveal, select],
  )

  const toggle = useCallback((id: string) => setCollapsed((c) => { const n = new Set(c); if (n.has(id)) n.delete(id); else n.add(id); return n }), [])
  const showDepth = (l: number) => setCollapsed(new Set(idx.data.nodes.filter((n) => n.layer === l && (idx.children.get(n.id) ?? []).length > 0).map((n) => n.id)))

  const to2D = useCallback(async (l: number) => {
    if (busy) return
    setBusy(true)
    saved.current = scene.current?.camera() ?? null
    setLayer(l)
    await Promise.all([tween(520, setFade), scene.current?.topDown(l, reduced() ? 0 : 520)])
    setLeaving(false)
    setMode('2d')
    setBusy(false)
  }, [busy])

  const to3D = useCallback(async () => {
    if (busy || mode !== '2d') return
    setBusy(true)
    setLeaving(true)
    await new Promise((r) => setTimeout(r, reduced() ? 0 : 180))
    setMode('3d')
    setLeaving(false)
    await Promise.all([tween(520, (t) => setFade(1 - t)), saved.current ? scene.current?.flyTo(saved.current, reduced() ? 0 : 520) : Promise.resolve()])
    setBusy(false)
  }, [busy, mode])

  const stepLayer = (d: number) => setLayer((l) => Math.max(0, Math.min(maxLayer, (l ?? 0) + d)))

  useEffect(() => {
    if (initialNode && idx.byId.has(initialNode)) setTimeout(() => scene.current?.focusNode(initialNode), 120)
  }, [initialNode, idx])

  const onKey = (e: React.KeyboardEvent) => {
    if ((e.target as HTMLElement).tagName === 'INPUT') return
    if (e.key === 'Escape') {
      if (mode === '2d') void to3D()
      else setSelected(null)
    }
  }
  const showLayer = layer != null && !(mode === '3d' && !busy && fade === 0) ? layer : null

  return (
    <div className="hx" onKeyDown={onKey}>
      <div className="hx-toolbar" role="toolbar" aria-label="Hierarchy controls">
        <div className="hx-search">
          <Icon name="search" size={14} />
          <input type="search" placeholder="Find a file, class, function or key…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a node" />
          {hits.length > 0 && (
            <ul className="hx-hits" role="listbox" aria-label="Matches">
              {hits.map((h) => (
                <li key={h.id}>
                  <button type="button" role="option" aria-selected={h.id === selected} onClick={() => { pick(h.id); setQ('') }}>
                    <strong>{h.name}</strong> <span className="muted">{h.kind} · {h.path}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="hx-layers" role="group" aria-label="Layers">
          {data.layers.map((l) => (
            <button
              key={l.key}
              type="button"
              className={`hx-chip${layer === l.index ? ' on' : ''}`}
              aria-pressed={layer === l.index}
              onClick={() => { setLayer(l.index); if (mode === '3d') scene.current?.focusLayer(l.index) }}
              title={`${l.label}: select this layer${mode === '3d' ? ' and fly the camera to it' : ''}`}
            >
              {l.index + 1} {l.label.split(' ')[0]}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={layer == null || mode === '2d' || busy}
          onClick={() => layer != null && void to2D(layer)}
          title={layer == null ? 'Select a layer first: click a layer plane, a node, or a layer chip' : `Open layer ${layer + 1} as an interactive 2D view`}
        >
          <Icon name="layers" size={14} /> {layer == null ? 'Open layer in 2D' : `Open “${data.layers[layer].label.split(' ')[0]}” in 2D`}
        </button>
        {mode === '3d' && (
          <>
            <label className="hx-depth">
              Detail
              <select aria-label="Show down to layer" value="" onChange={(e) => { if (e.target.value !== '') showDepth(Number(e.target.value)) }}>
                <option value="" disabled>Show down to…</option>
                {data.layers.slice(1).map((l) => <option key={l.key} value={l.index}>{l.label}</option>)}
              </select>
            </label>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setCollapsed(new Set())} disabled={collapsed.size === 0}>Expand all</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => scene.current?.stepLayer(-1)} aria-label="Move camera up one layer">▲</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => scene.current?.stepLayer(1)} aria-label="Move camera down one layer">▼</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => scene.current?.zoom(0.8)} aria-label="Zoom in">+</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => scene.current?.zoom(1.25)} aria-label="Zoom out">−</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => scene.current?.fit()}>Reset view</button>
          </>
        )}
      </div>
      {overlay && (
        <div className="hx-legend" aria-label="Legend: what the colours mean">
          {LEGEND.map(([k, label]) => (
            <span key={k}><i style={{ background: MARK_FILL[k] }} /> {label}</span>
          ))}
          {overlay.unmapped.length > 0 && (
            <span className="muted" title={overlay.unmapped.join('\n')}>{overlay.unmapped.length} recorded item(s) are not in the hierarchy</span>
          )}
        </div>
      )}
      <div className="hx-body">
        <div className="hx-stage">
          <Scene3D
            ref={scene}
            idx={idx}
            vis={vis}
            pos={pos}
            overlay={overlay}
            selected={selected}
            selectedLayer={showLayer}
            fade={fade}
            onSelect={select}
            onSelectLayer={(l) => setLayer(l)}
          />
          {mode === '3d' && <p className="hx-hint">Drag to rotate · right-drag / Shift-drag to pan · wheel to zoom · click a node or a plane · double-click focuses · arrows, +/−, PgUp/PgDn, Q/E, Home from the keyboard</p>}
          {mode === '2d' && layer != null && (
            <div className={`hx-2d-wrap${leaving ? ' leaving' : ''}`}>
              <Layer2D
                idx={idx}
                vis={vis}
                pos={pos}
                layer={layer}
                selected={selected}
                overlay={overlay}
                onSelect={select}
                onLayer={stepLayer}
                onBack={() => void to3D()}
                onOpen={(id) => {
                  const k = (idx.children.get(id) ?? []).find((c) => vis.has(c))
                  select(id)
                  if (k) setLayer(idx.byId.get(k)?.layer ?? layer)
                }}
              />
            </div>
          )}
        </div>
        <Inspector
          idx={idx}
          id={selected}
          overlay={overlay}
          collapsed={collapsed}
          onSelect={pick}
          onToggle={toggle}
          onOpenLayer={(l) => (mode === '2d' ? setLayer(l) : void to2D(l))}
          onFocus={(id) => { if (mode === '2d') void to3D().then(() => scene.current?.focusNode(id)); else scene.current?.focusNode(id) }}
        />
      </div>
      <p className="muted hx-foot">
        Source: {data.source}. {data.stats.links} dependency links; {data.stats.excluded.test_nodes} test nodes in {data.stats.excluded.test_files} test files are left out. Graph hash {data.stats.graph_content_hash.slice(0, 12)}.
      </p>
    </div>
  )
}
