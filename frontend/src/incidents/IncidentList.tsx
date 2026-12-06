import { useEffect, useMemo, useState } from 'react'
import { firstLine } from '../dashboard/Dashboard'
import type { SystemInfo } from '../insights/data'
import { apiGet, errorMessage } from '../shared/api'
import { shortId } from '../shared/format'
import { incidentHref } from '../shared/router'
import { StateBadge } from '../shared/StateBadge'
import { ALL_STATES, type IncidentPage, type IncidentState, type Report } from '../shared/types'
import { Empty, ErrorBox, Icon, Loading, Time } from '../shared/ui'
import { diagnosisOf, testsTag, type Derived } from './derive'
import { reviewBadge } from './parts'

const PAGE_SIZE = 20
/** Status tabs shown as pills; every other state stays reachable through the State select. */
const TABS: { state: IncidentState | ''; label: string }[] = [
  { state: '', label: 'All' },
  { state: 'REVIEW_PENDING', label: 'Review pending' },
  { state: 'VERIFIED', label: 'Verified' },
  { state: 'UNVERIFIED', label: 'Unverified' },
  { state: 'INCONCLUSIVE', label: 'Inconclusive' },
  { state: 'REVIEWED', label: 'Reviewed' },
  { state: 'CREATED', label: 'Created' },
]

function stateFromHash(): IncidentState | '' {
  const m = /[?&]state=([A-Z_]+)/.exec(window.location.hash)
  return m && (ALL_STATES as string[]).includes(m[1]) ? (m[1] as IncidentState) : ''
}

export function DerivedTag({ d }: { d: Derived }) {
  return (
    <span className={d.tone === 'none' ? 'muted' : `tag tag-${d.tone}`} title={d.title}>
      {d.label}
    </span>
  )
}

export function IncidentList() {
  const [state, setState] = useState<IncidentState | ''>(stateFromHash)
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState<IncidentPage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [counts, setCounts] = useState<Record<string, number> | null>(null)
  const [reports, setReports] = useState<Record<string, Report | null>>({})
  const [search, setSearch] = useState(() => {
    const m = /[?&]q=([^&]*)/.exec(window.location.hash)
    return m ? decodeURIComponent(m[1]) : ''
  })

  useEffect(() => {
    const on = () => {
      setState(stateFromHash())
      setOffset(0)
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])

  useEffect(() => {
    let cancelled = false
    setPage(null)
    setError(null)
    const q = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) })
    if (state) q.set('state', state)
    apiGet<IncidentPage>(`/incidents?${q}`)
      .then((p) => !cancelled && setPage(p))
      .catch((e) => !cancelled && setError(errorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [state, offset, reloadKey])

  useEffect(() => {
    let live = true
    apiGet<SystemInfo>('/insights/system')
      .then((s) => live && setCounts({ '': s.incidents_total, ...s.incidents_by_state }))
      .catch(() => live && setCounts(null))
    return () => {
      live = false
    }
  }, [reloadKey])

  // Diagnosis target, tests and review come from each visible row's report (at most PAGE_SIZE requests).
  useEffect(() => {
    if (!page) return
    let live = true
    for (const i of page.items) {
      apiGet<Report>(`/incidents/${i.id}/report`)
        .then((r) => live && setReports((m) => ({ ...m, [i.id]: r })))
        .catch(() => live && setReports((m) => ({ ...m, [i.id]: null })))
    }
    return () => {
      live = false
    }
  }, [page])

  const pick = (s: IncidentState | '') => {
    setState(s)
    setOffset(0)
  }

  const visible = useMemo(() => {
    if (!page) return []
    const q = search.trim().toLowerCase()
    if (!q) return page.items
    return page.items.filter((i) =>
      [i.symptom, i.service, i.id, i.cause_class, i.case_id, reports[i.id]?.root_cause.target].some((v) => v?.toLowerCase().includes(q)),
    )
  }, [page, search, reports])

  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Investigations</h1>
          <div className="sub">Browse every incident the pipeline has handled, newest first. Open one for its full workspace.</div>
        </div>
        <a className="btn btn-primary" href="#/incidents/new">
          <Icon name="plus" /> New investigation
        </a>
      </div>
      <div className="pg-tabs" role="tablist" aria-label="Status">
        {TABS.filter((t) => t.state === '' || !counts || (counts[t.state] ?? 0) > 0 || state === t.state).map((t) => (
          <button key={t.label} role="tab" aria-selected={state === t.state} onClick={() => pick(t.state)}>
            {t.label}
            {counts && <span className="count">{counts[t.state] ?? 0}</span>}
          </button>
        ))}
      </div>
      <section className="card" aria-label="Incident list">
        <div className="pg-toolbar">
          <label style={{ flex: 1 }}>
            <span className="sr-only">Search symptoms</span>
            <input
              type="search"
              placeholder="Search this page by symptom, service, case id, category or diagnosed target"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <label>
            State
            <select value={state} onChange={(e) => pick(e.target.value as IncidentState | '')}>
              <option value="">All states</option>
              {ALL_STATES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
        </div>
        {error && (
          <div style={{ padding: 16 }}>
            <ErrorBox onRetry={() => setReloadKey((k) => k + 1)}>Could not load incidents: {error}</ErrorBox>
          </div>
        )}
        {!page && !error && <Loading label="Loading incidents…" lines={6} />}
        {page && page.items.length === 0 && (
          <Empty title={state ? `No incidents in state ${state}.` : 'No incidents yet.'}>
            {state ? (
              <a href="#/incidents" onClick={() => setState('')}>
                Clear the filter
              </a>
            ) : (
              <>
                Create one with <a href="#/incidents/new">New incident</a>.
              </>
            )}
          </Empty>
        )}
        {page && page.items.length > 0 && (
          <>
            {visible.length === 0 ? (
              <Empty title="No incidents on this page match your search." compact />
            ) : (
              <div className="table-wrap">
                <table className="pg-table">
                  <thead>
                    <tr>
                      <th>Case</th>
                      <th>Title</th>
                      <th className="hide-sm">Repository</th>
                      <th className="hide-sm">Fault type</th>
                      <th>Status</th>
                      <th>Diagnosis</th>
                      <th className="hide-sm">Tests</th>
                      <th className="hide-sm">Review</th>
                      <th className="hide-sm">Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visible.map((i) => {
                      const r = reports[i.id]
                      const d = diagnosisOf(i)
                      return (
                        <tr key={i.id}>
                          <td>
                            <a className="mono" href={incidentHref(i.id)}>
                              {i.case_id ?? shortId(i.id)}
                            </a>
                            <div className="cell-sub">{i.source}</div>
                          </td>
                          <td>
                            <a className="title" href={incidentHref(i.id)} title={i.symptom ?? undefined}>
                              {firstLine(i.symptom) ?? '(no symptom)'}
                            </a>
                          </td>
                          <td className="hide-sm">
                            <span className="mono">lab/{i.service ?? '—'}</span>
                          </td>
                          <td className="hide-sm">{i.cause_class ? <code>{i.cause_class}</code> : <span className="muted">—</span>}</td>
                          <td>
                            <StateBadge state={i.state} />
                          </td>
                          <td>
                            <DerivedTag d={d} />
                            {r?.root_cause.target && (
                              <div className="cell-sub mono" title={r.root_cause.target}>
                                {r.root_cause.target.length > 48 ? `…${r.root_cause.target.slice(-47)}` : r.root_cause.target}
                              </div>
                            )}
                          </td>
                          <td className="hide-sm">{r ? <DerivedTag d={testsTag(r, i.state)} /> : <span className="muted">…</span>}</td>
                          <td className="hide-sm">{r ? <DerivedTag d={reviewBadge(r, i.state)} /> : <span className="muted">…</span>}</td>
                          <td className="hide-sm">
                            <Time iso={i.updated_at} />
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <div className="pager">
              <button className="btn btn-sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>
                Previous
              </button>
              <button
                className="btn btn-sm"
                disabled={offset + page.items.length >= page.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </button>
              <span className="spacer" />
              <span>
                {page.offset + 1}–{page.offset + page.items.length} of {page.total}
              </span>
            </div>
          </>
        )}
      </section>
    </>
  )
}
