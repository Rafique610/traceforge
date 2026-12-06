import { useMemo, useState } from 'react'
import { useApi, type RepoFile, type Repository } from '../insights/data'
import { Empty, ErrorBox, Icon, Loading, Pill, Time } from '../shared/ui'

type Tab = 'symbols' | 'graph' | 'health'
const base = (p: string) => p.split('/').pop() ?? p
const DEFAULT = 'lab/worker/settings.py'

/** Repository: the real lab code the TF-A4 cases are injected into, its code graph (file-level view of
 *  the AST graph) and the embedding index state. Snapshot built by scripts/build_showcase_insights.py. */
export function RepositoryPage() {
  const { data, error, reload } = useApi<Repository>('/insights/repository')
  const [sel, setSel] = useState<string | null>(() => new URLSearchParams(window.location.hash.split('?')[1] ?? '').get('file')) // #/repository?file=… deep link (from the hierarchy)
  const [q, setQ] = useState('')
  const [tab, setTab] = useState<Tab>('graph')
  const [open, setOpen] = useState<Record<string, boolean>>({})

  const current = useMemo(() => {
    if (!data) return null
    return data.files.find((f) => f.path === (sel ?? DEFAULT)) ?? data.files.find((f) => f.in_graph) ?? data.files[0]
  }, [data, sel])

  const tree = useMemo(() => {
    const dirs = new Map<string, RepoFile[]>()
    const needle = q.trim().toLowerCase()
    for (const f of data?.files ?? []) {
      const hit = !needle || f.path.toLowerCase().includes(needle) || f.symbols.some((s) => s.name.toLowerCase().includes(needle))
      if (!hit) continue
      const d = f.path.split('/').slice(0, -1).join('/')
      dirs.set(d, [...(dirs.get(d) ?? []), f])
    }
    return [...dirs.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [data, q])

  if (error) return <ErrorBox onRetry={reload}>Could not load the repository snapshot: {error}</ErrorBox>
  if (!data || !current) return <Loading label="Loading repository…" />

  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Repository</h1>
          <div className="sub">
            {data.repository}: {data.files.length} files, {data.graph_stats.nodes} graph nodes, {data.graph_stats.edges} edges. Read-only
            snapshot of what retrieval indexes.
          </div>
        </div>
      </div>
      <div className="pg-repo">
        <section className="card" aria-labelledby="r-tree">
          <header>
            <h2 id="r-tree">File explorer</h2>
            <span className="meta">
              <Icon name="branch" size={12} /> main
            </span>
          </header>
          <div style={{ padding: '10px 12px 4px' }}>
            <input type="search" placeholder="Search files and symbols" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search files and symbols" style={{ width: '100%' }} />
          </div>
          <div className="pg-tree" role="tree" aria-label="Files">
            {tree.length === 0 && <p className="muted" style={{ padding: '6px 12px' }}>No file or symbol matches.</p>}
            {tree.map(([dir, files]) => {
              const shut = open[dir] === false && !q
              return (
                <div key={dir} role="group">
                  <button className="dir" onClick={() => setOpen((o) => ({ ...o, [dir]: shut }))} aria-expanded={!shut}>
                    <Icon name={shut ? 'chevron-right' : 'chevron-down'} size={12} /> {dir}
                  </button>
                  {!shut &&
                    files.map((f) => (
                      <button key={f.path} role="treeitem" aria-current={f.path === current.path} onClick={() => setSel(f.path)} style={{ paddingLeft: 30 }}>
                        <Icon name="file" size={12} /> {base(f.path)}
                        <span className="dim">{f.in_graph ? `${f.symbols.length} sym` : 'not in graph'}</span>
                      </button>
                    ))}
                </div>
              )
            })}
          </div>
        </section>

        <div className="pg-col">
          <section className="card" aria-labelledby="r-file">
            <header>
              <h2 id="r-file" className="mono" style={{ fontSize: 14 }}>
                {current.path}
              </h2>
              <span className="meta">
                {current.lines} lines · {current.in_graph ? `${current.symbols.length} symbols in graph` : 'not parsed into the graph'}
              </span>
            </header>
            <div className="pg-tabs" role="tablist" style={{ padding: '12px 16px 0', margin: 0 }}>
              {(['graph', 'symbols', 'health'] as Tab[]).map((t) => (
                <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
                  {t === 'graph' ? 'Graph' : t === 'symbols' ? 'Symbols' : 'Index health'}
                </button>
              ))}
            </div>
            <div style={{ padding: '8px 0 6px' }}>
              {tab === 'graph' && <FileGraph data={data} file={current} onPick={setSel} />}
              {tab === 'symbols' && <Symbols data={data} file={current} />}
              {tab === 'health' && <IndexHealth data={data} />}
            </div>
          </section>
        </div>
      </div>
    </>
  )
}

function FileGraph({ data, file, onPick }: { data: Repository; file: RepoFile; onPick: (p: string) => void }) {
  const nbrs = useMemo(() => {
    const m = new Map<string, { out: string[]; in: string[] }>()
    for (const e of data.file_edges) {
      if (e.from === file.path) {
        const r = m.get(e.to) ?? { out: [], in: [] }
        r.out.push(...Object.keys(e.types))
        m.set(e.to, r)
      } else if (e.to === file.path) {
        const r = m.get(e.from) ?? { out: [], in: [] }
        r.in.push(...Object.keys(e.types))
        m.set(e.from, r)
      }
    }
    return [...m.entries()].slice(0, 14)
  }, [data, file])
  if (!file.in_graph) {
    return (
      <Empty title="This file is not in the code graph" compact>
        <p>{data.index.not_indexed.note}</p>
      </Empty>
    )
  }
  if (nbrs.length === 0) return <Empty title="No cross-file edges for this file" compact />
  const W = 720
  const H = 400
  const cx = W / 2
  const cy = H / 2
  const R = 150
  const pos = nbrs.map((_, i) => {
    const a = (i / nbrs.length) * Math.PI * 2 - Math.PI / 2
    return [cx + R * 1.55 * Math.cos(a), cy + R * Math.sin(a)]
  })
  const box = (label: string) => Math.max(70, label.length * 7 + 18)
  return (
    <>
      <svg className="pg-graph" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Dependency graph of ${file.path}: ${nbrs.length} connected files`}>
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0 0L10 5L0 10z" fill="var(--border-strong)" />
          </marker>
        </defs>
        {nbrs.map(([p, r], i) => {
          const [x, y] = pos[i]
          const types = [...new Set([...r.out, ...r.in])].join(', ')
          return (
            <g key={p}>
              <line className="edge" x1={cx} y1={cy} x2={x} y2={y} markerEnd={r.out.length ? 'url(#arr)' : undefined} markerStart={r.in.length ? 'url(#arr)' : undefined} />
              <text className="lbl" x={(cx + x) / 2} y={(cy + y) / 2 - 4} textAnchor="middle">
                {types}
              </text>
            </g>
          )
        })}
        {nbrs.map(([p], i) => {
          const [x, y] = pos[i]
          const w = box(base(p))
          return (
            <g key={p} className="node" onClick={() => onPick(p)} tabIndex={0} role="button" aria-label={`Open ${p}`} onKeyDown={(e) => e.key === 'Enter' && onPick(p)}>
              <title>{p}</title>
              <rect x={x - w / 2} y={y - 14} width={w} height={28} rx={14} />
              <text x={x} y={y + 4} textAnchor="middle">
                {base(p)}
              </text>
            </g>
          )
        })}
        <g className="node center">
          <title>{file.path}</title>
          <rect x={cx - box(base(file.path)) / 2 - 6} y={cy - 17} width={box(base(file.path)) + 12} height={34} rx={17} />
          <text x={cx} y={cy + 4} textAnchor="middle" style={{ fontWeight: 700 }}>
            {base(file.path)}
          </text>
        </g>
      </svg>
      <p className="muted" style={{ fontSize: 12, padding: '0 16px', margin: 0 }}>
        File-level view of the AST code graph: an arrow points from the file that calls, imports or reads config to the file it depends on.
        Click a file to move the centre. {nbrs.length === 14 ? 'Showing the first 14 neighbours.' : ''}
      </p>
    </>
  )
}

function Symbols({ data, file }: { data: Repository; file: RepoFile }) {
  const calls = useMemo(() => {
    const ids = new Set(file.symbols.map((s) => s.id))
    const m = new Map<string, { out: string[]; in: string[] }>()
    for (const e of data.symbol_edges) {
      if (ids.has(e.from)) m.set(e.from, { out: [...(m.get(e.from)?.out ?? []), `${e.type} → ${e.to}`], in: m.get(e.from)?.in ?? [] })
      if (ids.has(e.to)) m.set(e.to, { in: [...(m.get(e.to)?.in ?? []), `${e.from} → ${e.type}`], out: m.get(e.to)?.out ?? [] })
    }
    return m
  }, [data, file])
  if (file.symbols.length === 0) return <Empty title="No symbols recorded for this file" compact />
  return (
    <div role="table" aria-label="Symbols">
      <div className="pg-sym" role="row" style={{ fontWeight: 600, color: 'var(--muted)', fontSize: 12 }}>
        <span>Kind</span>
        <span>Name · callers and callees</span>
        <span>Lines</span>
      </div>
      {file.symbols.map((s) => {
        const c = calls.get(s.id)
        return (
          <div className="pg-sym" role="row" key={s.id}>
            <span className="k">{s.kind.replace('_', ' ')}</span>
            <span style={{ minWidth: 0 }}>
              <span className="mono">{s.name}</span>
              {c && (
                <span className="muted" style={{ display: 'block', fontSize: 11.5, overflowWrap: 'anywhere' }}>
                  {[...c.in.slice(0, 3), ...c.out.slice(0, 3)].join(' · ')}
                  {c.in.length + c.out.length > 6 ? ' …' : ''}
                </span>
              )}
            </span>
            <span className="mono muted">{s.start != null ? `${s.start}–${s.end ?? s.start}` : '—'}</span>
          </div>
        )
      })}
    </div>
  )
}

function IndexHealth({ data }: { data: Repository }) {
  const live = data.index.live
  const m = data.index.measured_incremental
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <div className="pg-health">
        <span className={`mark ${live ? '' : 'warn'}`}>
          <Icon name={live ? 'check' : 'alert'} />
        </span>
        <span>
          <strong>{live ? 'Embedding index built' : 'No live index recorded'}</strong>
          {live && (
            <span className="muted">
              {live.chunks} chunks · {live.model} ({live.dims} dims) · last built <Time iso={live.indexed_at} />
            </span>
          )}
        </span>
      </div>
      <dl className="pg-kv">
        <dt>Code graph</dt>
        <dd>
          {data.graph_stats.nodes} nodes, {data.graph_stats.edges} edges from {data.graph_stats.python_files} Python files, built in{' '}
          {data.graph_stats.build_s}s
        </dd>
        <dt>Re-index</dt>
        <dd>
          Incremental and content-addressed: only changed chunks are re-embedded; moved code reuses its vector. Not triggerable from
          this read-only console.
        </dd>
        <dt>Not indexed</dt>
        <dd>
          {data.index.not_indexed.note}{' '}
          <span className="muted mono">{data.index.not_indexed.toml_files.join(', ')}</span>
        </dd>
      </dl>
      {m && (
        <div className="table-wrap" style={{ margin: '0 16px 12px' }}>
          <table>
            <caption style={{ textAlign: 'left', padding: '0 0 8px', fontWeight: 600 }}>
              Measured incremental re-indexing <Pill tone="none">{m.embedding_model}</Pill>
            </caption>
            <thead>
              <tr>
                <th>Step</th>
                <th className="num">Files re-parsed</th>
                <th className="num">Chunks embedded</th>
                <th className="num">Reused</th>
                <th className="num">Deleted</th>
                <th className="num">Sync (s)</th>
              </tr>
            </thead>
            <tbody>
              {m.steps.map((s) => (
                <tr key={s.step}>
                  <td className="cell-wrap">{s.step}</td>
                  <td className="num">{s.graph.reparsed}</td>
                  <td className="num">{s.index_sync.texts_embedded}</td>
                  <td className="num">{s.index_sync.reused}</td>
                  <td className="num">{s.index_sync.deleted}</td>
                  <td className="num">{s.index_sync_s}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted" style={{ fontSize: 12 }}>{m.note}</p>
        </div>
      )}
    </div>
  )
}
