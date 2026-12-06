/** One data set behind both views: the real code-graph hierarchy served by /insights/hierarchy. */

export interface HLayer {
  index: number
  key: string
  label: string
}
export interface HNode {
  id: string
  layer: number
  kind: string
  name: string
  parent: string | null
  path?: string
  start?: number
  end?: number
  signature?: string
}
export interface HLink {
  source: string
  target: string
  type: string
}
export interface HData {
  layers: HLayer[]
  nodes: HNode[]
  links: HLink[]
  stats: { by_layer: Record<string, number>; links: number; excluded: { test_nodes: number; test_files: number }; graph_content_hash: string }
  path_prefix: string
  source: string
  generated_at: string
}

export interface Index {
  data: HData
  byId: Map<string, HNode>
  children: Map<string, string[]>
  incoming: Map<string, HLink[]>
  outgoing: Map<string, HLink[]>
  byLayer: Map<number, HNode[]>
}

export function buildIndex(data: HData): Index {
  const byId = new Map(data.nodes.map((n) => [n.id, n]))
  const children = new Map<string, string[]>()
  const byLayer = new Map<number, HNode[]>()
  for (const n of data.nodes) {
    if (n.parent) children.set(n.parent, [...(children.get(n.parent) ?? []), n.id])
    byLayer.set(n.layer, [...(byLayer.get(n.layer) ?? []), n])
  }
  const incoming = new Map<string, HLink[]>()
  const outgoing = new Map<string, HLink[]>()
  for (const l of data.links) {
    outgoing.set(l.source, [...(outgoing.get(l.source) ?? []), l])
    incoming.set(l.target, [...(incoming.get(l.target) ?? []), l])
  }
  return { data, byId, children, incoming, outgoing, byLayer }
}

export const ancestors = (idx: Index, id: string): HNode[] => {
  const out: HNode[] = []
  for (let n = idx.byId.get(id)?.parent; n; n = idx.byId.get(n)?.parent ?? null) {
    const node = idx.byId.get(n)
    if (!node) break
    out.unshift(node)
  }
  return out
}

export function descendants(idx: Index, id: string): string[] {
  const out: string[] = []
  const stack = [...(idx.children.get(id) ?? [])]
  while (stack.length) {
    const c = stack.pop() as string
    out.push(c)
    stack.push(...(idx.children.get(c) ?? []))
  }
  return out
}

/** Nodes shown given the collapsed branches: a collapsed node stays, its descendants go. */
export function visibleIds(idx: Index, collapsed: ReadonlySet<string>): Set<string> {
  const vis = new Set<string>()
  const walk = (id: string) => {
    vis.add(id)
    if (collapsed.has(id)) return
    for (const c of idx.children.get(id) ?? []) walk(c)
  }
  const root = idx.data.nodes.find((n) => n.parent === null)
  if (root) walk(root.id)
  return vis
}

export interface Pos {
  x: number
  z: number
}

/**
 * Plane layout shared by 3D and 2D. Leaves of the visible tree take serpentine grid slots in depth-first
 * order; a parent sits at the centroid of its children, so branches line up from layer to layer.
 */
export function layoutNodes(idx: Index, vis: ReadonlySet<string>): Map<string, Pos> {
  const kids = (id: string) => (idx.children.get(id) ?? []).filter((c) => vis.has(c))
  const leaves: string[] = []
  const root = idx.data.nodes.find((n) => n.parent === null)
  if (!root) return new Map()
  const collect = (id: string, collapsed = false) => {
    const k = collapsed ? [] : kids(id)
    if (k.length === 0) leaves.push(id)
    else k.forEach((c) => collect(c))
  }
  collect(root.id)
  const cols = Math.max(1, Math.ceil(Math.sqrt(leaves.length * 1.7)))
  const pos = new Map<string, Pos>()
  leaves.forEach((id, i) => {
    const row = Math.floor(i / cols)
    const col = row % 2 === 0 ? i % cols : cols - 1 - (i % cols)
    pos.set(id, { x: col, z: row })
  })
  const place = (id: string): Pos => {
    const have = pos.get(id)
    if (have) return have
    const ps = kids(id).map(place)
    const p = { x: ps.reduce((a, q) => a + q.x, 0) / ps.length, z: ps.reduce((a, q) => a + q.z, 0) / ps.length }
    pos.set(id, p)
    return p
  }
  place(root.id)
  // two nodes of one layer must not sit on the same spot
  const taken = new Map<string, number>()
  for (const id of [...pos.keys()].sort()) {
    const n = idx.byId.get(id) as HNode
    const p = pos.get(id) as Pos
    const key = `${n.layer}:${p.x.toFixed(2)}:${p.z.toFixed(2)}`
    const k = taken.get(key) ?? 0
    taken.set(key, k + 1)
    if (k) pos.set(id, { x: p.x + 0.34 * k, z: p.z + 0.34 * k })
  }
  return pos
}

export const LAYER_GAP = 3.4
export const worldOf = (p: Pos, layer: number): [number, number, number] => [p.x, -layer * LAYER_GAP, p.z]

export function bounds(pos: ReadonlyMap<string, Pos>): { cx: number; cz: number; w: number; d: number } {
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity
  for (const p of pos.values()) {
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); z0 = Math.min(z0, p.z); z1 = Math.max(z1, p.z)
  }
  if (!Number.isFinite(x0)) return { cx: 0, cz: 0, w: 1, d: 1 }
  return { cx: (x0 + x1) / 2, cz: (z0 + z1) / 2, w: x1 - x0 + 1, d: z1 - z0 + 1 }
}

export function search(idx: Index, q: string, limit = 12): HNode[] {
  const needle = q.trim().toLowerCase()
  if (needle.length < 2) return []
  const out: HNode[] = []
  for (const n of idx.data.nodes) {
    if (n.layer === 0) continue
    if (n.name.toLowerCase().includes(needle) || (n.path ?? '').toLowerCase().includes(needle)) {
      out.push(n)
      if (out.length >= limit) break
    }
  }
  return out
}

/* ---------------- investigation overlay: only what the saved run recorded ---------------- */

export type Mark = 'retrieved' | 'diagnosed' | 'patched' | 'permission' | 'verified'
export interface Overlay {
  marks: Map<string, Map<Mark, string>> // node id -> mark -> why (from the record)
  unmapped: string[] // recorded items that are not nodes of the hierarchy
}

export interface OverlayInput {
  hits: { path: string; kind: string; start_line: number; end_line: number; score: number }[]
  target: string | null
  patchPaths: string[]
  permissionFiles: string[]
  permissionKeys: string[]
  verified: boolean
}

export const MARK_ORDER: Mark[] = ['verified', 'diagnosed', 'permission', 'patched', 'retrieved']

export function buildOverlay(idx: Index, inp: OverlayInput): Overlay {
  const marks = new Map<string, Map<Mark, string>>()
  const unmapped: string[] = []
  const prefix = idx.data.path_prefix
  const rel = (p: string) => (p.startsWith(prefix) ? p.slice(prefix.length) : p)
  const put = (id: string, m: Mark, why: string) => {
    const cur = marks.get(id) ?? new Map<Mark, string>()
    if (!cur.has(m)) cur.set(m, why)
    marks.set(id, cur)
  }
  const fileOf = (p: string) => (idx.byId.has(`file:${rel(p)}`) ? `file:${rel(p)}` : null)
  const innermost = (path: string, a: number, b: number): string | null => {
    let best: HNode | null = null
    for (const n of idx.data.nodes) {
      if (n.path === rel(path) && n.layer >= 4 && n.layer <= 5 && n.start != null && n.end != null && n.start <= b && n.end >= a)
        if (!best || n.end - n.start < (best.end ?? 0) - (best.start ?? 0)) best = n
    }
    return best?.id ?? null
  }
  inp.hits.forEach((h, i) => {
    const why = `retrieved, rank ${i + 1}, score ${h.score.toFixed(3)} (lines ${h.start_line}-${h.end_line})`
    const f = fileOf(h.path)
    const sym = innermost(h.path, h.start_line, h.end_line)
    if (!f && !sym) unmapped.push(`${h.path}:${h.start_line}`)
    if (f) put(f, 'retrieved', why)
    if (sym) put(sym, 'retrieved', why)
  })
  if (inp.target) {
    const [p, q] = inp.target.split('::')
    const sym = q ? [...idx.byId.values()].find((n) => n.path === rel(p) && n.layer >= 4 && (n.id.endsWith(`::${q}`) || n.name === q)) : undefined
    const key = !q ? [...idx.byId.values()].find((n) => n.layer === 6 && n.name.toLowerCase() === inp.target?.split('.').pop()?.toLowerCase()) : undefined
    const hit = sym ?? key ?? (fileOf(p) ? idx.byId.get(fileOf(p) as string) : undefined)
    if (hit) {
      put(hit.id, 'diagnosed', `diagnosed root cause: ${inp.target}`)
      if (hit.parent) put(hit.parent, 'diagnosed', `contains the diagnosed target ${inp.target}`)
    } else unmapped.push(`diagnosis ${inp.target}`)
  }
  for (const p of inp.patchPaths) {
    const f = fileOf(p)
    if (f) {
      put(f, 'patched', 'the proposed patch edits this file')
      if (inp.verified) put(f, 'verified', 'the patch passed the recorded verification')
    } else unmapped.push(`patch ${p}`)
  }
  for (const p of inp.permissionFiles) {
    const f = fileOf(p)
    if (f) put(f, 'permission', 'a permission request names this file')
  }
  for (const k of inp.permissionKeys) {
    const bare = k.split('.').pop()?.toLowerCase() ?? ''
    for (const n of idx.byId.values())
      if (n.layer === 6 && (n.name.toLowerCase() === bare || n.name.toLowerCase() === bare.replace(/^[a-z]+_/, ''))) put(n.id, 'permission', `permission request for ${k}`)
  }
  return { marks, unmapped }
}

export const topMark = (o: Overlay | null, id: string): Mark | null => {
  const m = o?.marks.get(id)
  return m ? (MARK_ORDER.find((k) => m.has(k)) ?? null) : null
}
