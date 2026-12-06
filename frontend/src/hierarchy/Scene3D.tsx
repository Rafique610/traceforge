import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef } from 'react'
import { type Camera, clampCamera, ease, fitDistance, lerpCamera, pan, project } from './camera'
import { type HNode, type Index, LAYER_GAP, type Overlay, type Pos, bounds, topMark, worldOf } from './model'

export interface SceneHandle {
  camera: () => Camera
  fit: () => void
  focusLayer: (layer: number) => void
  focusNode: (id: string) => void
  topDown: (layer: number, ms?: number) => Promise<void>
  flyTo: (c: Camera, ms?: number) => Promise<void>
  move: (dx: number, dy: number, dz: number) => void
  rotate: (dyaw: number, dpitch: number) => void
  zoom: (factor: number) => void
  stepLayer: (delta: number) => void
}

interface Props {
  idx: Index
  vis: ReadonlySet<string>
  pos: ReadonlyMap<string, Pos>
  overlay: Overlay | null
  selected: string | null
  selectedLayer: number | null
  /** 0..1: how far the layers other than `selectedLayer` have faded (the move into the 2D view) */
  fade: number
  onSelect: (id: string | null) => void
  onSelectLayer: (layer: number) => void
}

const HOME: Camera = { yaw: -0.62, pitch: 0.42, dist: 40, tx: 0, ty: 0, tz: 0 }
export const MARK_COLOR: Record<string, string> = {
  retrieved: '--warn',
  diagnosed: '--bad',
  permission: '#7a4fd6',
  patched: '--info',
  verified: '--ok',
}
const LAYER_TINT = ['#17231f', '#087653', '#079669', '#3f8f78', '#5f9d8a', '#7fae9e', '#9bbfb1']

function css(name: string, fallback: string): string {
  if (name.startsWith('#')) return name
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

interface Spot {
  id: string
  x: number
  y: number
  r: number
  depth: number
}

export const Scene3D = forwardRef<SceneHandle, Props>(function Scene3D(props, ref) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const cam = useRef<Camera>({ ...HOME })
  const spots = useRef<Spot[]>([])
  const hover = useRef<string | null>(null)
  const dirty = useRef(true)
  const anim = useRef<number | null>(null)
  const p = useRef(props)
  p.current = props
  const fitted = useRef(false)
  const homeRef = useRef<() => Camera>(() => HOME)
  const sized = useRef(false)

  const draw = useCallback(() => {
    const cv = canvas.current
    const ctx = cv?.getContext?.('2d')
    if (!cv || !ctx) return
    const dpr = window.devicePixelRatio || 1
    const w = cv.clientWidth, h = cv.clientHeight
    if (!sized.current && w > 0 && h > 0 && p.current.pos.size > 0) {
      sized.current = true // first real size: fit the model to the actual aspect ratio
      cam.current = clampCamera(homeRef.current())
    }
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr)
      cv.height = Math.round(h * dpr)
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, h)
    const { idx, vis, pos, overlay, selected, selectedLayer, fade } = p.current
    const C = cam.current
    const border = css('--border-strong', '#cfdad4'), text = css('--text', '#17231f'), muted = css('--muted', '#5f6e67')
    const surface = css('--surface', '#fff'), accent = css('--accent', '#079669'), accentSoft = css('--accent-soft', '#e8f6ef')
    const layerAlpha = (l: number) => (selectedLayer != null && l !== selectedLayer ? 1 - fade : 1)
    const b = bounds(pos)
    const nodes = idx.data.nodes.filter((n) => vis.has(n.id))
    const layersPresent = [...new Set(nodes.map((n) => n.layer))].sort((a, c) => a - c)

    // layer planes, far to near
    const planes = layersPresent.map((l) => {
      const y = -l * LAYER_GAP, m = 1.1
      const corners = [[b.cx - b.w / 2 - m, y, b.cz - b.d / 2 - m], [b.cx + b.w / 2 + m, y, b.cz - b.d / 2 - m], [b.cx + b.w / 2 + m, y, b.cz + b.d / 2 + m], [b.cx - b.w / 2 - m, y, b.cz + b.d / 2 + m]] as const
      const pr = corners.map((c) => project(C, c, w, h))
      return { l, pr, depth: project(C, [b.cx, y, b.cz], w, h)?.depth ?? 0 }
    }).sort((a, c) => c.depth - a.depth) // fmt: skip
    for (const pl of planes) {
      if (pl.pr.some((q) => !q)) continue
      const a = layerAlpha(pl.l)
      if (a <= 0.02) continue
      const sel = selectedLayer === pl.l
      ctx.globalAlpha = a * (sel ? 0.9 : 0.62)
      ctx.beginPath()
      pl.pr.forEach((q, i) => (i ? ctx.lineTo(q!.x, q!.y) : ctx.moveTo(q!.x, q!.y)))
      ctx.closePath()
      ctx.fillStyle = sel ? accentSoft : surface
      ctx.fill()
      ctx.globalAlpha = a
      ctx.strokeStyle = sel ? accent : border
      ctx.lineWidth = sel ? 1.6 : 1
      ctx.stroke()
      const lab = idx.data.layers[pl.l]
      const q = pl.pr[3]!
      ctx.fillStyle = sel ? accent : muted
      ctx.font = '600 11px Inter, system-ui, sans-serif'
      ctx.fillText(`${pl.l + 1} · ${lab.label} (${nodes.filter((n) => n.layer === pl.l).length})`, q.x + 4, q.y + 14)
    }
    ctx.globalAlpha = 1

    // parent-child lines
    const pos3 = (n: HNode) => worldOf(pos.get(n.id) as Pos, n.layer)
    const path = new Set<string>()
    if (selected) {
      for (let n = idx.byId.get(selected); n; n = n.parent ? idx.byId.get(n.parent) : undefined) path.add(n.id)
    }
    for (const n of nodes) {
      if (!n.parent || !vis.has(n.parent)) continue
      const par = idx.byId.get(n.parent) as HNode
      const a = Math.min(layerAlpha(n.layer), layerAlpha(par.layer))
      if (a <= 0.02) continue
      const s0 = project(C, pos3(par), w, h), s1 = project(C, pos3(n), w, h)
      if (!s0 || !s1) continue
      const on = path.has(n.id) && path.has(par.id)
      const kid = selected != null && n.parent === selected
      ctx.globalAlpha = a * (on || kid ? 0.95 : 0.2)
      ctx.strokeStyle = on || kid ? accent : text
      ctx.lineWidth = on || kid ? 1.6 : 0.8
      ctx.beginPath(); ctx.moveTo(s0.x, s0.y); ctx.lineTo(s1.x, s1.y); ctx.stroke()
    }
    // cross links of the selected node only (calls, imports, config reads): the real graph edges
    if (selected && vis.has(selected)) {
      const ls = [...(idx.outgoing.get(selected) ?? []), ...(idx.incoming.get(selected) ?? [])]
      for (const l of ls) {
        const a = idx.byId.get(l.source), c = idx.byId.get(l.target)
        if (!a || !c || !vis.has(a.id) || !vis.has(c.id)) continue
        const s0 = project(C, pos3(a), w, h), s1 = project(C, pos3(c), w, h)
        if (!s0 || !s1) continue
        ctx.globalAlpha = Math.min(layerAlpha(a.layer), layerAlpha(c.layer)) * 0.9
        ctx.strokeStyle = css('--info', '#4a6a8f')
        ctx.setLineDash([5, 4]); ctx.lineWidth = 1.3
        const mx = (s0.x + s1.x) / 2, my = Math.min(s0.y, s1.y) - 26
        ctx.beginPath(); ctx.moveTo(s0.x, s0.y); ctx.quadraticCurveTo(mx, my, s1.x, s1.y); ctx.stroke()
        ctx.setLineDash([])
      }
    }
    ctx.globalAlpha = 1

    // nodes, far to near
    const out: Spot[] = []
    const drawn = nodes.map((n) => ({ n, s: project(C, pos3(n), w, h) })).filter((e) => e.s).sort((a, c) => c.s!.depth - a.s!.depth) // fmt: skip
    for (const { n, s } of drawn) {
      const a = layerAlpha(n.layer)
      if (a <= 0.02 || !s) continue
      const r = Math.max(2.4, Math.min(11, 0.2 * s.scale)) * (n.layer === 0 ? 1.7 : 1)
      const mark = topMark(overlay, n.id)
      ctx.globalAlpha = a
      ctx.beginPath(); ctx.arc(s.x, s.y, r, 0, Math.PI * 2)
      ctx.fillStyle = mark ? css(MARK_COLOR[mark], '#888') : LAYER_TINT[n.layer % LAYER_TINT.length]
      ctx.fill()
      if (mark) { ctx.lineWidth = 2; ctx.strokeStyle = surface; ctx.stroke() }
      if (n.id === selected || n.id === hover.current) {
        ctx.beginPath(); ctx.arc(s.x, s.y, r + 4, 0, Math.PI * 2)
        ctx.lineWidth = 2; ctx.strokeStyle = n.id === selected ? accent : muted; ctx.stroke()
      }
      const showLabel = n.id === selected || n.id === hover.current || (mark && s.scale > 14) || s.scale > 34 || n.layer <= 1
      if (showLabel) {
        ctx.font = `${n.id === selected ? 600 : 500} 11px Inter, system-ui, sans-serif`
        const tw = ctx.measureText(n.name).width
        ctx.globalAlpha = a * 0.92
        ctx.fillStyle = surface
        ctx.fillRect(s.x + r + 3, s.y - 8, tw + 6, 16)
        ctx.globalAlpha = a
        ctx.fillStyle = text
        ctx.fillText(n.name, s.x + r + 6, s.y + 4)
      }
      if (a > 0.5) out.push({ id: n.id, x: s.x, y: s.y, r: r + 3, depth: s.depth })
    }
    ctx.globalAlpha = 1
    spots.current = out
  }, [])

  useEffect(() => {
    let live = true
    const loop = () => {
      if (!live) return
      if (dirty.current) {
        dirty.current = false
        draw()
      }
      raf = requestAnimationFrame(loop)
    }
    let raf = requestAnimationFrame(loop)
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => (dirty.current = true)) : null
    if (canvas.current) ro?.observe(canvas.current)
    return () => {
      live = false
      cancelAnimationFrame(raf)
      ro?.disconnect()
    }
  }, [draw])

  useEffect(() => {
    dirty.current = true
  }, [props.vis, props.pos, props.overlay, props.selected, props.selectedLayer, props.fade])

  const set = (c: Camera) => {
    cam.current = clampCamera(c)
    dirty.current = true
  }
  const flyTo = useCallback((to: Camera, ms = 650) => {
    if (anim.current) cancelAnimationFrame(anim.current)
    const from = cam.current, t0 = performance.now()
    return new Promise<void>((resolve) => {
      const step = (now: number) => {
        const t = Math.min(1, (now - t0) / ms)
        set(lerpCamera(from, to, ease(t)))
        if (t < 1) anim.current = requestAnimationFrame(step)
        else { anim.current = null; resolve() }
      }
      if (ms <= 0 || typeof requestAnimationFrame === 'undefined') { set(to); resolve() } else anim.current = requestAnimationFrame(step)
    })
  }, [])

  const home = useCallback(() => {
    const { pos } = p.current
    const b = bounds(pos)
    const cv = canvas.current
    const aspect = cv && cv.clientHeight ? cv.clientWidth / cv.clientHeight : 1.6
    const layers = Math.max(1, p.current.idx.data.layers.length)
    return { ...HOME, dist: fitDistance(b.w, b.d + layers * 1.2, aspect), tx: b.cx, ty: -((layers - 1) * LAYER_GAP) / 2, tz: b.cz }
  }, [])

  const handle = useMemo<SceneHandle>(() => ({
    camera: () => ({ ...cam.current }),
    fit: () => void flyTo(home()),
    focusLayer: (layer) => {
      const b = bounds(p.current.pos)
      const aspect = canvas.current ? canvas.current.clientWidth / Math.max(1, canvas.current.clientHeight) : 1.6
      void flyTo({ yaw: cam.current.yaw, pitch: 0.95, dist: fitDistance(b.w, b.d, aspect) * 0.9, tx: b.cx, ty: -layer * LAYER_GAP, tz: b.cz })
    },
    focusNode: (id) => {
      const n = p.current.idx.byId.get(id), q = p.current.pos.get(id)
      if (!n || !q) return
      const [x, y, z] = worldOf(q, n.layer)
      void flyTo({ ...cam.current, tx: x, ty: y, tz: z, dist: Math.min(cam.current.dist, 16) })
    },
    topDown: (layer, ms = 650) => {
      const b = bounds(p.current.pos)
      const aspect = canvas.current ? canvas.current.clientWidth / Math.max(1, canvas.current.clientHeight) : 1.6
      return flyTo({ yaw: 0, pitch: Math.PI / 2 - 0.001, dist: fitDistance(b.w, b.d, aspect), tx: b.cx, ty: -layer * LAYER_GAP, tz: b.cz }, ms)
    },
    flyTo,
    move: (dx, dy, dz) => set({ ...cam.current, tx: cam.current.tx + dx, ty: cam.current.ty + dy, tz: cam.current.tz + dz }),
    rotate: (dyaw, dpitch) => set({ ...cam.current, yaw: cam.current.yaw + dyaw, pitch: cam.current.pitch + dpitch }),
    zoom: (f) => set({ ...cam.current, dist: cam.current.dist * f }),
    stepLayer: (d) => {
      const layer = Math.round(-cam.current.ty / LAYER_GAP) + d
      const max = p.current.idx.data.layers.length - 1
      void flyTo({ ...cam.current, ty: -Math.max(0, Math.min(max, layer)) * LAYER_GAP }, 350)
    },
  }), [flyTo, home])
  useImperativeHandle(ref, () => handle, [handle])
  homeRef.current = home

  useEffect(() => {
    if (fitted.current || p.current.pos.size === 0) return
    fitted.current = true
    set(home())
  }, [props.pos, home])

  // pointer interaction
  const drag = useRef<{ x: number; y: number; moved: number; mode: 'orbit' | 'pan' } | null>(null)
  const pick = (ev: { clientX: number; clientY: number }): string | null => {
    const r = canvas.current!.getBoundingClientRect()
    const x = ev.clientX - r.left, y = ev.clientY - r.top
    let best: Spot | null = null
    for (const s of spots.current) {
      const d = Math.hypot(s.x - x, s.y - y)
      if (d <= s.r + 2 && (!best || s.depth < best.depth)) best = s
    }
    return best?.id ?? null
  }
  const layerAt = (ev: { clientX: number; clientY: number }): number | null => {
    const r = canvas.current!.getBoundingClientRect()
    const w = r.width, h = r.height, x = ev.clientX - r.left, y = ev.clientY - r.top
    const b = bounds(p.current.pos)
    let hit: { l: number; depth: number } | null = null
    for (let l = 0; l < p.current.idx.data.layers.length; l++) {
      const y3 = -l * LAYER_GAP, m = 1.1
      const q = [[b.cx - b.w / 2 - m, b.cz - b.d / 2 - m], [b.cx + b.w / 2 + m, b.cz - b.d / 2 - m], [b.cx + b.w / 2 + m, b.cz + b.d / 2 + m], [b.cx - b.w / 2 - m, b.cz + b.d / 2 + m]].map(([qx, qz]) => project(cam.current, [qx, y3, qz], w, h)) // fmt: skip
      if (q.some((s) => !s)) continue
      let inside = false
      for (let i = 0, j = 3; i < 4; j = i++) {
        const a = q[i]!, c = q[j]!
        if (a.y > y !== c.y > y && x < ((c.x - a.x) * (y - a.y)) / (c.y - a.y) + a.x) inside = !inside
      }
      const d = project(cam.current, [b.cx, y3, b.cz], w, h)?.depth ?? 0
      if (inside && (!hit || d < hit.depth)) hit = { l, depth: d }
    }
    return hit?.l ?? null
  }

  useEffect(() => {
    const cv = canvas.current
    if (!cv) return
    const wheel = (e: WheelEvent) => {
      e.preventDefault()
      set({ ...cam.current, dist: cam.current.dist * Math.exp(e.deltaY * 0.0015) })
    }
    cv.addEventListener('wheel', wheel, { passive: false })
    return () => cv.removeEventListener('wheel', wheel)
  }, [])

  return (
    <canvas
      ref={canvas}
      className="hx-canvas"
      tabIndex={0}
      role="application"
      aria-label="Layered 3D repository hierarchy. Drag to rotate, right-drag or Shift-drag to pan, scroll to zoom, click a node to select it."
      onContextMenu={(e) => e.preventDefault()}
      onPointerDown={(e) => {
        canvas.current?.setPointerCapture?.(e.pointerId)
        drag.current = { x: e.clientX, y: e.clientY, moved: 0, mode: e.button === 2 || e.shiftKey ? 'pan' : 'orbit' }
      }}
      onPointerMove={(e) => {
        const d = drag.current
        if (!d) {
          const id = pick(e)
          if (id !== hover.current) { hover.current = id; dirty.current = true; if (canvas.current) canvas.current.style.cursor = id ? 'pointer' : 'grab' }
          return
        }
        const dx = e.clientX - d.x, dy = e.clientY - d.y
        d.moved += Math.abs(dx) + Math.abs(dy)
        d.x = e.clientX; d.y = e.clientY
        if (d.mode === 'pan') set(pan(cam.current, dx, dy, canvas.current?.clientHeight ?? 600))
        else set({ ...cam.current, yaw: cam.current.yaw - dx * 0.006, pitch: cam.current.pitch + dy * 0.006 })
      }}
      onPointerUp={(e) => {
        const d = drag.current
        drag.current = null
        if (!d || d.moved > 5) return
        const id = pick(e)
        if (id) p.current.onSelect(id)
        else {
          const l = layerAt(e)
          if (l != null) p.current.onSelectLayer(l)
          else p.current.onSelect(null)
        }
      }}
      onPointerLeave={() => { hover.current = null; dirty.current = true }}
      onDoubleClick={(e) => { const id = pick(e); if (id) handle.focusNode(id) }}
      onKeyDown={(e) => {
        const k = e.key, step = Math.max(0.5, cam.current.dist * 0.04)
        const h = handle
        const map: Record<string, () => void> = {
          ArrowLeft: () => h.move(-step, 0, 0), ArrowRight: () => h.move(step, 0, 0),
          ArrowUp: () => h.move(0, 0, -step), ArrowDown: () => h.move(0, 0, step),
          PageUp: () => h.stepLayer(-1), PageDown: () => h.stepLayer(1),
          '+': () => h.zoom(0.85), '=': () => h.zoom(0.85), '-': () => h.zoom(1.18),
          q: () => h.rotate(-0.15, 0), e: () => h.rotate(0.15, 0), Home: () => h.fit(),
        }
        if (map[k]) { e.preventDefault(); map[k]() }
      }}
    />
  )
})
