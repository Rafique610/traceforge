import { Fragment, useMemo, useState } from 'react'
import { Empty, ErrorBox, Loading, Pill } from '../shared/ui'
import { useApi } from './data'

/** GET /insights/results: the saved ledger rows as columns (built by scripts/build_showcase_insights.py). */
export interface ResultsData {
  generated_at: string
  source: string
  columns: string[]
  conditions: string[]
  rows: unknown[][]
  cases: Record<string, { service?: string; cause_class?: string; challenge_tags?: string[]; gold_files?: string[] }>
  counts: { cond: number; workload: string; by_status: Record<string, number> }[]
  ledger_rows: number
  kept_rows: number
}
type Row = Record<string, unknown> & { cond: number; case_id: string }

const PAGE = 40
const TONE: Record<string, 'ok' | 'bad' | 'warn' | 'none' | 'info'> = { VERIFIED: 'ok', FAILED: 'bad', ABSTAINED: 'warn', BLOCKED: 'info', INTERRUPTED: 'none' }

/** `G1/hybrid_declscope_multi_toml_perm-approve_safe/v5/incident_only/baseten:zai-org/GLM-5.3-Flash` -> readable parts. */
export function condLabel(c: string): { short: string; long: string } {
  const [arm, retrieval, , grounding, ...model] = c.split('/')
  const m = model.join('/').replace('zai-org/', '')
  const extra = retrieval.replace(/^hybrid_?/, '')
  const short = `${arm}${extra ? ` +${extra.replace(/_/g, ' +')}` : ''}${grounding === 'retrieved_config' ? ' +cfg grounding' : ''}`
  return { short, long: `${short} · ${m}` }
}
const yn = (v: unknown) => (v === true ? 'yes' : v === false ? 'no' : '—')
const num = (v: unknown) => (typeof v === 'number' ? v.toLocaleString() : '—')

export function RunsBrowser() {
  const { data, error, reload } = useApi<ResultsData>('/insights/results')
  const [cond, setCond] = useState<number | 'all'>('all')
  const [workload, setWorkload] = useState('test')
  const [category, setCategory] = useState('all')
  const [status, setStatus] = useState('all')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const [open, setOpen] = useState<string | null>(null)

  const rows = useMemo<Row[]>(() => (data ? data.rows.map((r) => Object.fromEntries(data.columns.map((c, i) => [c, r[i]])) as unknown as Row) : []), [data])
  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase()
    return rows.filter(
      (r) =>
        (cond === 'all' || r.cond === cond) &&
        (workload === 'all' || r.workload === workload) &&
        (category === 'all' || r.category === category) &&
        (status === 'all' || r.status === status) &&
        (!needle || r.case_id.toLowerCase().includes(needle) || String(r.diag_target ?? '').toLowerCase().includes(needle) || String(r.failure ?? '').toLowerCase().includes(needle)),
    )
  }, [rows, cond, workload, category, status, q])
  const tally = useMemo(() => {
    const t: Record<string, number> = {}
    for (const r of filtered) t[String(r.status)] = (t[String(r.status)] ?? 0) + 1
    return t
  }, [filtered])

  if (error) return <ErrorBox onRetry={reload}>Could not load the saved runs: {error}</ErrorBox>
  if (!data) return <Loading label="Loading saved runs…" />

  const reset = () => setPage(0)
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE))
  const shown = filtered.slice(page * PAGE, (page + 1) * PAGE)
  const sel = open ? filtered.find((r) => `${r.cond}|${r.case_id}|${r.workload}|${r.replicate}` === open) : null
  const siblings = sel ? rows.filter((r) => r.case_id === sel.case_id && r.workload === sel.workload && r.replicate === sel.replicate) : []
  const meta = sel ? data.cases[sel.case_id] : undefined
  const categories = [...new Set(rows.map((r) => String(r.category)))].sort()

  return (
    <>
      <section className="card" aria-labelledby="rb-h">
        <header>
          <h2 id="rb-h">Saved runs ({data.kept_rows} case results across {data.conditions.length} conditions)</h2>
        </header>
        <p className="muted pad">
          Every value is copied from the saved ledger ({data.source}); nothing is recomputed and nothing here calls a model. When a case was run again in the same condition, only the latest result is kept ({data.ledger_rows - data.kept_rows} older or interrupted duplicates are left out).
        </p>
        <div className="rb-filters" role="search" aria-label="Filter saved runs">
          <label>
            Condition
            <select value={String(cond)} onChange={(e) => { setCond(e.target.value === 'all' ? 'all' : Number(e.target.value)); reset() }}>
              <option value="all">All conditions</option>
              {data.conditions.map((c, i) => <option key={c} value={i}>{condLabel(c).long}</option>)}
            </select>
          </label>
          <label>
            Workload
            <select value={workload} onChange={(e) => { setWorkload(e.target.value); reset() }}>
              {['all', ...new Set(rows.map((r) => String(r.workload)))].map((w) => <option key={w} value={w}>{w === 'all' ? 'All workloads' : w}</option>)}
            </select>
          </label>
          <label>
            Category
            <select value={category} onChange={(e) => { setCategory(e.target.value); reset() }}>
              <option value="all">All categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label>
            Outcome
            <select value={status} onChange={(e) => { setStatus(e.target.value); reset() }}>
              <option value="all">All outcomes</option>
              {Object.keys(TONE).map((s) => <option key={s} value={s}>{s.toLowerCase()}</option>)}
            </select>
          </label>
          <label className="rb-q">
            Search
            <input type="search" placeholder="case id, diagnosed target or failure" value={q} onChange={(e) => { setQ(e.target.value); reset() }} />
          </label>
          <button type="button" className="btn btn-sm" onClick={() => { setCond('all'); setWorkload('test'); setCategory('all'); setStatus('all'); setQ(''); reset(); setOpen(null) }}>Reset filters</button>
        </div>
        <div className="rb-tally" aria-live="polite">
          <strong>{filtered.length}</strong> result{filtered.length === 1 ? '' : 's'}
          {Object.entries(tally).map(([s, n]) => <Pill key={s} tone={TONE[s] ?? 'none'}>{n} {s.toLowerCase()}</Pill>)}
          {cond === 'all' && workload === 'test' && <span className="muted"> (several conditions are mixed; pick one to compare like with like)</span>}
        </div>
        {filtered.length === 0 ? (
          <Empty title="No saved result matches these filters" compact>Reset the filters or choose another workload.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Case</th>{cond === 'all' && <th>Condition</th>}<th>Category</th><th>Outcome</th><th>Diagnosis</th><th>Diagnosed target</th><th>Failure</th><th>Rank</th><th>Attempts</th><th>Tokens in/out</th><th>Latency</th></tr>
              </thead>
              <tbody>
                {shown.map((r) => {
                  const key = `${r.cond}|${r.case_id}|${r.workload}|${r.replicate}`
                  return (
                    <tr key={key} aria-selected={open === key}>
                      <td><button type="button" className="hx-link-btn" onClick={() => setOpen(open === key ? null : key)} aria-expanded={open === key}>{r.case_id}{Number(r.replicate) > 0 ? ` r${r.replicate}` : ''}</button></td>
                      {cond === 'all' && <td className="muted">{condLabel(data.conditions[r.cond]).short}</td>}
                      <td>{String(r.category)}</td>
                      <td><Pill tone={TONE[String(r.status)] ?? 'none'}>{String(r.status).toLowerCase()}</Pill></td>
                      <td>{yn(r.diagnosis_correct)}</td>
                      <td className="mono">{String(r.diag_target ?? '—')}</td>
                      <td>{String(r.failure ?? '—')}</td>
                      <td>{num(r.retrieval_rank)}</td>
                      <td>{num(r.attempts)}</td>
                      <td>{num(r.input_tokens)} / {num(r.output_tokens)}</td>
                      <td>{typeof r.latency_ms === 'number' ? `${(r.latency_ms / 1000).toFixed(1)} s` : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        <div className="pager">
          <button type="button" className="btn btn-sm" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
          <button type="button" className="btn btn-sm" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Next</button>
          <span className="spacer" />
          <span>{filtered.length === 0 ? '0 of 0' : `${page * PAGE + 1}–${Math.min(filtered.length, (page + 1) * PAGE)} of ${filtered.length}`}</span>
        </div>
      </section>
      {sel && (
        <section className="card" aria-labelledby="rb-d" style={{ marginTop: 16 }}>
          <header>
            <h2 id="rb-d">{sel.case_id} · {condLabel(data.conditions[sel.cond]).long}</h2>
            <button type="button" className="btn btn-sm" onClick={() => setOpen(null)}>Close</button>
          </header>
          <div className="rb-detail">
            {meta && (
              <p className="muted">
                Service {meta.service}; fault class {meta.cause_class}; gold files {meta.gold_files?.join(', ') ?? '—'}; tags {meta.challenge_tags?.join(', ') ?? '—'}.
              </p>
            )}
            <dl className="hx-dl">
              {data.columns.filter((c) => c !== 'cond').map((c) => <Fragment key={c}><dt>{c.replace(/_/g, ' ')}</dt><dd className="mono">{typeof sel[c] === 'boolean' ? yn(sel[c]) : String(sel[c] ?? '—')}</dd></Fragment>)}
            </dl>
            <h3 className="mini-h">Same case in every condition ({siblings.length})</h3>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Condition</th><th>Outcome</th><th>Diagnosis</th><th>Failure</th></tr></thead>
                <tbody>
                  {siblings.map((s) => (
                    <tr key={s.cond}>
                      <td>{condLabel(data.conditions[s.cond]).long}</td>
                      <td><Pill tone={TONE[String(s.status)] ?? 'none'}>{String(s.status).toLowerCase()}</Pill></td>
                      <td>{yn(s.diagnosis_correct)}</td>
                      <td>{String(s.failure ?? '—')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}
    </>
  )
}
