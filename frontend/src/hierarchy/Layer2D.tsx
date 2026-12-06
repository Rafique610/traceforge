import { useEffect, useMemo, useRef, useState } from 'react'
import { Icon } from '../shared/ui'
import { type HNode, type Index, type Overlay, type Pos, topMark } from './model'

const S = 54 // pixels per layout unit
const TINT = ['#17231f', '#087653', '#079669', '#3f8f78', '#5f9d8a', '#7fae9e', '#9bbfb1']
export const MARK_FILL: Record<string, string> = {
  retrieved: 'var(--warn)',
  diagnosed: 'var(--bad)',
  permission: '#7a4fd6',
  patched: 'var(--info)',
  verified: 'var(--ok)',
}
const LINK_LABEL: Record<string, string> = {
  calls: 'calls', imports: 'imports', reads_config: 'reads config', declares_config: 'declares config',
  service_env: 'service env', depends_on: 'depends on', service_runs: 'runs',
}

interface VB { x: number; y: number; w: number; h: number }

interface Props {
  idx: Index
  vis: ReadonlySet<string>
  pos: ReadonlyMap<string, Pos>
  layer: number
  selected: string | null
  overlay: Overlay | null
  onSelect: (id: string | null) => void
  onLayer: (delta: number) => void
  onOpen: (id: string) => void
  onBack: () => void
}

/**
 * One layer of the same hierarchy as an SVG plane. Node positions are the 3D layout (x, z), so the
 * plane looks like the 3D layer seen from above. Only links whose two ends are both in this layer are
 * drawn; parents appear as labelled groups. Pan by dragging, zoom with the wheel or the buttons.
 */
export function Layer2D({ idx, vis, pos, layer, selected, overlay, onSelect, onLayer, onOpen, onBack }: Props) {
  const nodes = useMemo(() => (idx.byLayer.get(layer) ?? []).filter((n) => vis.has(n.id) && pos.has(n.id)), [idx, vis, pos, layer])
  const ids = useMemo(() => new Set(nodes.map((n) => n.id)), [nodes])
  const fit = useMemo<VB>(() => {
    if (!nodes.length) return { x: 0, y: 0, w: 600, h: 400 }
    const xs = nodes.map((n) => (pos.get(n.id) as Pos).x * S), zs = nodes.map((n) => (pos.get(n.id) as Pos).z * S)
    const m = 70
    const x0 = Math.min(...xs) - m, x1 = Math.max(...xs) + m, z0 = Math.min(...zs) - m, z1 = Math.max(...zs) + m
    return { x: x0, y: z0, w: Math.max(260, x1 - x0), h: Math.max(180, z1 - z0) }
  }, [nodes, pos])
  const [vb, setVb] = useState<VB>(fit)
  useEffect(() => setVb(fit), [fit])
  const svg = useRef<SVGSVGElement>(null)
  const drag = useRef<{ x: number; y: number; moved: number } | null>(null)

  const groups = useMemo(() => {
    const g = new Map<string, HNode[]>()
    for (const n of nodes) if (n.parent) g.set(n.parent, [...(g.get(n.parent) ?? []), n])
    return [...g.entries()].map(([pid, ns]) => {
      const xs = ns.map((n) => (pos.get(n.id) as Pos).x * S), zs = ns.map((n) => (pos.get(n.id) as Pos).z * S)
      return { pid, name: idx.byId.get(pid)?.name ?? pid, x: Math.min(...xs) - 26, y: Math.min(...zs) - 30, w: Math.max(...xs) - Math.min(...xs) + 52, h: Math.max(...zs) - Math.min(...zs) + 62, n: ns.length }
    })
  }, [nodes, pos, idx])

  const links = useMemo(() => idx.data.links.filter((l) => ids.has(l.source) && ids.has(l.target) && l.source !== l.target), [idx, ids])
  const focus = selected && ids.has(selected) ? selected : null

  useEffect(() => {
    const el = svg.current
    if (!el) return
    const wheel = (e: WheelEvent) => {
      e.preventDefault()
      const r = el.getBoundingClientRect()
      const f = Math.exp(e.deltaY * 0.0015)
      setVb((v) => {
        const px = v.x + ((e.clientX - r.left) / r.width) * v.w, py = v.y + ((e.clientY - r.top) / r.height) * v.h
        const w = Math.max(80, Math.min(fit.w * 6, v.w * f)), h = (w / v.w) * v.h
        return { x: px - ((px - v.x) / v.w) * w, y: py - ((py - v.y) / v.h) * h, w, h }
      })
    }
    el.addEventListener('wheel', wheel, { passive: false })
    return () => el.removeEventListener('wheel', wheel)
  }, [fit])

  const zoom = (f: number) => setVb((v) => ({ x: v.x + (v.w * (1 - f)) / 2, y: v.y + (v.h * (1 - f)) / 2, w: v.w * f, h: v.h * f }))
  const lay = idx.data.layers[layer]
  const max = idx.data.layers.length - 1

  return (
    <div className="hx-2d" role="region" aria-label={`Layer ${layer + 1}: ${lay.label}, 2D view`}>
      <div className="hx-2d-bar">
        <button type="button" className="btn btn-sm" onClick={onBack} title="Animate back to the 3D view; selection and camera are kept">
          <Icon name="layers" size={14} /> Back to 3D
        </button>
        <div className="hx-stepper" role="group" aria-label="Layer">
          <button type="button" className="btn btn-ghost btn-sm" disabled={layer <= 0} onClick={() => onLayer(-1)} aria-label="Previous layer (towards the repository)">‹</button>
          <strong>
            {layer + 1} / {max + 1} · {lay.label}
          </strong>
          <button type="button" className="btn btn-ghost btn-sm" disabled={layer >= max} onClick={() => onLayer(1)} aria-label="Next layer (towards variables)">›</button>
        </div>
        <span className="muted">{nodes.length} shown</span>
        <span className="hx-spacer" />
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => zoom(0.8)} aria-label="Zoom in">+</button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => zoom(1.25)} aria-label="Zoom out">−</button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setVb(fit)}>Fit</button>
      </div>
      <svg
        ref={svg}
        className="hx-svg"
        viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
        preserveAspectRatio="xMidYMid meet"
        onPointerDown={(e) => {
          drag.current = { x: e.clientX, y: e.clientY, moved: 0 }
          ;(e.currentTarget as SVGSVGElement).setPointerCapture?.(e.pointerId)
        }}
        onPointerMove={(e) => {
          const d = drag.current
          if (!d) return
          const r = e.currentTarget.getBoundingClientRect()
          const dx = e.clientX - d.x, dy = e.clientY - d.y
          d.moved += Math.abs(dx) + Math.abs(dy)
          d.x = e.clientX
          d.y = e.clientY
          setVb((v) => ({ ...v, x: v.x - (dx / r.width) * v.w, y: v.y - (dy / r.height) * v.h }))
        }}
        onPointerUp={(e) => {
          const moved = (drag.current?.moved ?? 0) > 5
          drag.current = null
          if (!moved && (e.target as Element).tagName === 'svg') onSelect(null)
        }}
      >
        {groups.map((g) => (
          <g key={g.pid} className="hx-group">
            <rect x={g.x} y={g.y} width={g.w} height={g.h} rx={10} />
            <text x={g.x + 8} y={g.y + 14}>{g.name} ({g.n})</text>
          </g>
        ))}
        {links.map((l, i) => {
          const a = pos.get(l.source) as Pos, b = pos.get(l.target) as Pos
          const on = focus != null && (l.source === focus || l.target === focus)
          const mx = ((a.x + b.x) / 2) * S, my = ((a.z + b.z) / 2) * S - 18
          return (
            <path key={i} className={`hx-link${on ? ' on' : ''}`} d={`M${a.x * S},${a.z * S} Q${mx},${my} ${b.x * S},${b.z * S}`}>
              <title>{`${idx.byId.get(l.source)?.name} ${LINK_LABEL[l.type] ?? l.type} ${idx.byId.get(l.target)?.name}`}</title>
            </path>
          )
        })}
        {nodes.map((n) => {
          const p = pos.get(n.id) as Pos
          const mark = topMark(overlay, n.id)
          const sel = n.id === selected
          const kids = (idx.children.get(n.id) ?? []).length
          return (
            <g
              key={n.id}
              className={`hx-node${sel ? ' sel' : ''}`}
              transform={`translate(${p.x * S},${p.z * S})`}
              role="button"
              tabIndex={0}
              aria-label={`${n.kind} ${n.name}${mark ? `, ${mark}` : ''}`}
              aria-pressed={sel}
              onClick={(e) => { e.stopPropagation(); onSelect(n.id) }}
              onDoubleClick={(e) => { e.stopPropagation(); onOpen(n.id) }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(n.id) }
                if (e.key === 'ArrowDown' && kids) { e.preventDefault(); onOpen(n.id) }
              }}
            >
              <circle r={layer === 0 ? 15 : 9} fill={mark ? MARK_FILL[mark] : TINT[layer % TINT.length]} />
              {sel && <circle className="ring" r={(layer === 0 ? 15 : 9) + 5} />}
              <text y={(layer === 0 ? 15 : 9) + 14} textAnchor="middle">{n.name.length > 24 ? `${n.name.slice(0, 23)}…` : n.name}</text>
              <title>{`${n.kind}: ${n.name}${n.path ? `\n${n.path}${n.start ? `:${n.start}` : ''}` : ''}${kids ? `\n${kids} children (double-click to open the next layer)` : ''}`}</title>
            </g>
          )
        })}
        {nodes.length === 0 && <text x={vb.x + 20} y={vb.y + 30} className="hx-empty">Nothing in this layer is currently visible (a parent branch is collapsed).</text>}
      </svg>
      <p className="hx-hint">Drag to pan · wheel to zoom · click to select · double-click (or ↓) opens the next layer on that node · Esc returns to 3D</p>
    </div>
  )
}
