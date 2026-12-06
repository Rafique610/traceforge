import { Icon, Pill } from '../shared/ui'
import { type HLink, type HNode, type Index, type Mark, type Overlay, ancestors, descendants } from './model'

const REL: Record<string, [string, string]> = {
  calls: ['Callees (calls)', 'Callers'],
  imports: ['Imports', 'Imported by'],
  reads_config: ['Reads configuration', 'Read by'],
  declares_config: ['Declares', 'Declared by'],
  service_env: ['Service environment', 'Used as service environment by'],
  depends_on: ['Depends on', 'Required by'],
  service_runs: ['Runs', 'Run by'],
}
const MARK_LABEL: Record<Mark, string> = {
  retrieved: 'Retrieved',
  diagnosed: 'Diagnosed target',
  permission: 'Permission request',
  patched: 'Patched',
  verified: 'Verified',
}
const CAP = 20

function Refs({ title, ids, idx, onSelect }: { title: string; ids: string[]; idx: Index; onSelect: (id: string) => void }) {
  if (!ids.length) return null
  return (
    <div className="hx-ref">
      <h4>
        {title} <span className="muted">({ids.length})</span>
      </h4>
      <ul>
        {ids.slice(0, CAP).map((id) => {
          const n = idx.byId.get(id)
          return (
            <li key={id}>
              <button type="button" className="hx-link-btn" onClick={() => onSelect(id)} title={n?.path ?? id}>
                {n?.name ?? id}
              </button>
              {n && <span className="muted"> {n.kind}</span>}
            </li>
          )
        })}
      </ul>
      {ids.length > CAP && <p className="muted">+{ids.length - CAP} more</p>}
    </div>
  )
}

interface Props {
  idx: Index
  id: string | null
  overlay: Overlay | null
  collapsed: ReadonlySet<string>
  onSelect: (id: string) => void
  onToggle: (id: string) => void
  onOpenLayer: (layer: number) => void
  onFocus: (id: string) => void
}

/** Everything shown here comes from the hierarchy snapshot or the saved investigation; nothing is inferred. */
export function Inspector({ idx, id, overlay, collapsed, onSelect, onToggle, onOpenLayer, onFocus }: Props) {
  const node: HNode | undefined = id ? idx.byId.get(id) : undefined
  if (!node)
    return (
      <aside className="hx-inspector" aria-label="Node inspector">
        <h3>Inspector</h3>
        <p className="muted">Select a node (click it in 3D or 2D) to see its type, path, parents, children, dependencies and any recorded investigation evidence.</p>
      </aside>
    )
  const kids = idx.children.get(node.id) ?? []
  const all = descendants(idx, node.id)
  const out = idx.outgoing.get(node.id) ?? [], inc = idx.incoming.get(node.id) ?? []
  const group = (ls: HLink[], end: 'target' | 'source') => {
    const g = new Map<string, string[]>()
    for (const l of ls) g.set(l.type, [...(g.get(l.type) ?? []), l[end]])
    return g
  }
  const o = group(out, 'target'), i = group(inc, 'source')
  const marks = overlay?.marks.get(node.id)
  const layer = idx.data.layers[node.layer]
  return (
    <aside className="hx-inspector" aria-label="Node inspector">
      <h3>{node.name}</h3>
      <div className="hx-badges">
        <Pill tone="accent">{node.kind}</Pill>
        <Pill tone="none">layer {node.layer + 1}: {layer.label}</Pill>
      </div>
      <dl className="hx-dl">
        {node.path && (<><dt>Path</dt><dd className="mono">{idx.data.path_prefix}{node.path}{node.start ? `:${node.start}${node.end && node.end !== node.start ? `-${node.end}` : ''}` : ''}</dd></>)}
        {node.signature && (<><dt>Symbol</dt><dd className="mono">{node.signature}</dd></>)}
        <dt>Id</dt><dd className="mono">{node.id}</dd>
        <dt>Contains</dt><dd>{kids.length} direct, {all.length} in total</dd>
      </dl>
      <div className="hx-actions">
        <button type="button" className="btn btn-sm" onClick={() => onFocus(node.id)}>Focus in 3D</button>
        <button type="button" className="btn btn-sm" onClick={() => onOpenLayer(node.layer)}>Open layer in 2D</button>
        {kids.length > 0 && (
          <button type="button" className="btn btn-sm" onClick={() => onToggle(node.id)}>
            {collapsed.has(node.id) ? `Expand (${kids.length})` : 'Collapse branch'}
          </button>
        )}
        {node.kind === 'file' && node.path && (
          <a className="btn btn-sm" href={`#/repository?file=${encodeURIComponent(idx.data.path_prefix + node.path)}`}>
            <Icon name="repo" size={14} /> Open in Repository
          </a>
        )}
      </div>
      {marks && marks.size > 0 && (
        <div className="hx-ref">
          <h4>Investigation references <span className="muted">(saved run)</span></h4>
          <ul>
            {[...marks.entries()].map(([m, why]) => (
              <li key={m}><strong>{MARK_LABEL[m]}:</strong> {why}</li>
            ))}
          </ul>
        </div>
      )}
      <Refs title="Parents (root first)" ids={ancestors(idx, node.id).map((n) => n.id)} idx={idx} onSelect={onSelect} />
      <Refs title="Children" ids={kids} idx={idx} onSelect={onSelect} />
      {[...o.entries()].map(([t, ids]) => <Refs key={`o${t}`} title={REL[t]?.[0] ?? t} ids={ids} idx={idx} onSelect={onSelect} />)}
      {[...i.entries()].map(([t, ids]) => <Refs key={`i${t}`} title={REL[t]?.[1] ?? `${t} (incoming)`} ids={ids} idx={idx} onSelect={onSelect} />)}
      {!out.length && !inc.length && <p className="muted">No dependency edges recorded for this node in the code graph.</p>}
    </aside>
  )
}
