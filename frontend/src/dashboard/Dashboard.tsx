import { useHealth } from '../health/HealthBadge'
import { EVENT_TEXT } from '../incidents/parts'
import { FinalResults } from '../insights/FinalResults'
import { useApi, type Experiments, type Repository, type SystemInfo } from '../insights/data'
import { shortId } from '../shared/format'
import { incidentHref } from '../shared/router'
import { StateBadge } from '../shared/StateBadge'
import type { IncidentPage } from '../shared/types'
import { Empty, ErrorBox, Icon, Loading, Pill, Time, type IconName } from '../shared/ui'

const BENCH = ['G1', 'G0', 'L1', 'L0', 'G1+cfg+declscope+recov', 'RC2']
const SHORT: Record<string, string> = { 'G1+cfg+declscope+recov': 'RC1 final', RC2: 'RC2' }

/** Workspace home. Every number is read from the API: /insights/system (live DB counts and the audit
 *  trail), /incidents, and the committed D4 result snapshot (/insights/experiments). */
export function Dashboard() {
  const sys = useApi<SystemInfo>('/insights/system')
  const recent = useApi<IncidentPage>('/incidents?limit=6&offset=0')
  const exp = useApi<Experiments>('/insights/experiments')
  const repo = useApi<Repository>('/insights/repository')
  const { state: health, health: hb } = useHealth()

  const s = sys.data
  const g1 = exp.data?.conditions.find((c) => c.id === 'G1')
  const rc1 = exp.data?.conditions.find((c) => c.id === 'G1+cfg+declscope+recov')
  const rc2 = exp.data?.conditions.find((c) => c.id === 'RC2')
  const verifiedEver = s?.incidents_ever_reached?.VERIFIED ?? 0

  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Welcome back</h1>
          <div className="sub">
            {s?.showcase
              ? 'Read-only showcase: recorded investigations from the D4 evaluation. No model calls are made here.'
              : 'Incident → evidence → diagnosis → patch → sandbox tests → engineer review.'}
          </div>
        </div>
        <a className="btn btn-primary" href="#/demo">
          <Icon name="play" /> Start Guided Demo
        </a>
      </div>

      {sys.error && (
        <ErrorBox onRetry={sys.reload}>Could not load incident counts: {sys.error}</ErrorBox>
      )}
      <div className="pg-kpis">
        <Kpi id="total" icon="history" label="Total investigations" href="#/incidents" value={s?.incidents_total} note="Stored in this deployment" />
        <Kpi
          id="queue"
          icon="shield"
          label="Review queue"
          href="#/incidents?state=REVIEW_PENDING"
          value={s?.incidents_by_state.REVIEW_PENDING ?? (s ? 0 : undefined)}
          note="Awaiting a hash-bound engineer decision"
        />
        <Kpi
          id="verified"
          icon="check-circle"
          label="Sandbox-verified patches"
          value={s ? verifiedEver : undefined}
          note={s ? `of ${s.incidents_total} reached VERIFIED (audit trail)` : ''}
        />
        <Kpi
          id="bench"
          icon="trophy"
          label="Verified repairs (RC2, opt-in)"
          href="#/evaluation"
          value={rc2 ? `${rc2.verified.n}/${rc2.verified.of}` : g1 ? `${g1.verified.n}/${g1.verified.of}` : undefined}
          note={rc2 ? `Frozen RC1 ${rc1?.verified.n}/${rc1?.verified.of} · factorial G1 ${g1?.verified.n}/${g1?.verified.of} · one run, not held-out` : 'Verified repairs on the 106-case test split'}
        />
      </div>

      <div className="pg-grid">
        <div className="pg-col">
          {exp.data && <FinalResults d={exp.data} compact />}
          <section className="card" aria-labelledby="d-recent">
            <header>
              <h2 id="d-recent">Recent investigations</h2>
              <a className="link-sm" href="#/incidents">
                View all →
              </a>
            </header>
            {recent.error && (
              <div className="pad">
                <ErrorBox onRetry={recent.reload}>{recent.error}</ErrorBox>
              </div>
            )}
            {!recent.data && !recent.error && <Loading label="Loading investigations…" lines={4} />}
            {recent.data && recent.data.items.length === 0 && (
              <Empty title="No investigations yet">
                <p>
                  <a href="#/incidents/new">Start one</a> or open the <a href="#/demo">guided demo</a>.
                </p>
              </Empty>
            )}
            {recent.data && recent.data.items.length > 0 && (
              <ul className="pg-rows">
                {recent.data.items.map((i) => (
                  <li key={i.id}>
                    <span className="id">{i.case_id ?? shortId(i.id)}</span>
                    <a className="t" href={incidentHref(i.id)} title={i.symptom ?? undefined}>
                      {firstLine(i.symptom) ?? <span className="muted">(no symptom)</span>}
                    </a>
                    <span className="muted hide-sm">{i.service ?? '—'}</span>
                    <StateBadge state={i.state} />
                    <span className="when">
                      <Time iso={i.updated_at} />
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card" aria-labelledby="d-exp">
            <header>
              <h2 id="d-exp">D4 evaluation: verified repair rate (factorial, frozen RC1, RC2)</h2>
              <a className="link-sm" href="#/evaluation">
                Open analytics →
              </a>
            </header>
            {exp.error && <div className="pad"><ErrorBox onRetry={exp.reload}>{exp.error}</ErrorBox></div>}
            {!exp.data && !exp.error && <Loading label="Loading results…" lines={4} />}
            {exp.data && <BenchBars exp={exp.data} />}
            {exp.data && (
              <p className="muted" style={{ padding: '0 16px 14px', fontSize: 12.5, margin: 0 }}>
                2×2 factorial on {exp.data.dataset}. Differences are not statistically significant (exact McNemar p ≥ 0.22); graph
                retrieval raised Recall@10, but that did not translate into more repairs. The last two bars are the frozen RC1 final run and the opt-in RC2 run (one run, designed after seeing these failures, not a held-out estimate).
              </p>
            )}
          </section>
        </div>

        <div className="pg-col">
          <section className="card" aria-labelledby="d-health">
            <header>
              <h2 id="d-health">System health</h2>
              {s && <Pill tone={s.showcase ? 'info' : 'accent'}>{s.showcase ? 'Read-only showcase' : s.env}</Pill>}
            </header>
            <div className="pg-health">
              <span className={`mark ${health === 'ok' ? '' : health === 'loading' ? 'warn' : 'bad'}`}>
                <Icon name={health === 'ok' ? 'check' : 'alert'} />
              </span>
              <span>
                <strong>{health === 'ok' ? 'API and database up' : health === 'loading' ? 'Checking…' : `API ${health}`}</strong>
                <span className="muted">{hb ? `version ${hb.version} · db ${hb.db}` : ''}</span>
              </span>
            </div>
            <dl className="pg-kv">
              <dt>Model calls</dt>
              <dd>{s ? (s.model_calls_enabled ? `enabled (${s.llm_provider})` : 'disabled on this deployment') : '—'}</dd>
              <dt>Retrieval</dt>
              <dd>{s?.retrieval ?? '—'}</dd>
              <dt>Embedding index</dt>
              <dd>
                {repo.data?.index.live
                  ? `${repo.data.index.live.chunks} chunks · ${repo.data.index.live.model}, last built `
                  : repo.data
                    ? 'no live index recorded'
                    : '—'}
                {repo.data?.index.live && <Time iso={repo.data.index.live.indexed_at} />}
              </dd>
              <dt>Code graph</dt>
              <dd>
                {repo.data ? `${repo.data.graph_stats.nodes} nodes · ${repo.data.graph_stats.edges} edges · ${repo.data.graph_stats.python_files} Python files` : '—'}
              </dd>
            </dl>
          </section>

          <section className="card" aria-labelledby="d-act">
            <header>
              <h2 id="d-act">Latest state changes</h2>
            </header>
            {s && s.recent_events.length === 0 && <Empty title="No activity recorded" compact />}
            {s && s.recent_events.length > 0 && (
              <ul className="pg-feed">
                {s.recent_events.map((e, k) => (
                  <li key={k}>
                    <span className={`dot ${e.to_state === 'UNVERIFIED' ? 'bad' : e.to_state === 'INCONCLUSIVE' ? 'warn' : ''}`} />
                    <span>
                      <a href={incidentHref(e.incident_id)}>{e.to_state ? (EVENT_TEXT[e.to_state] ?? e.to_state) : e.event_type.replace(/_/g, ' ')}</a>{' '}
                      <span className="muted mono">{shortId(e.incident_id)}</span>
                      <br />
                      <span className="when">
                        {e.actor} · <Time iso={e.created_at} />
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card" aria-labelledby="d-quick">
            <header>
              <h2 id="d-quick">Quick actions</h2>
            </header>
            <div className="pg-quick">
              <a href="#/demo">
                <Icon name="play" /> Guided demo
              </a>
              <a href="#/incidents/new">
                <Icon name="plus" /> New investigation
              </a>
              <a href="#/repository">
                <Icon name="graph" /> Dependency graph
              </a>
              <a href="#/evaluation">
                <Icon name="chart" /> Experiments
              </a>
            </div>
          </section>
        </div>
      </div>
    </>
  )
}

function Kpi({ id, icon, label, value, note, href }: { id: string; icon: IconName; label: string; value: number | string | undefined; note: string; href?: string }) {
  const body = (
    <>
      <div className="label">
        <Icon name={icon} size={14} /> {label}
      </div>
      <div className="value">{value ?? '—'}</div>
      <div className="note">{note}</div>
    </>
  )
  return href ? (
    <a className="pg-kpi" href={href} data-testid={`kpi-${id}`}>
      {body}
    </a>
  ) : (
    <div className="pg-kpi" data-testid={`kpi-${id}`}>
      {body}
    </div>
  )
}

export function BenchBars({ exp }: { exp: Experiments }) {
  const rows = BENCH.map((id) => exp.conditions.find((c) => c.id === id)).filter((c) => c != null)
  const max = Math.max(0.01, ...rows.map((c) => c.verified.rate ?? 0))
  return (
    <>
      <div className="pg-vbars" role="list" aria-label="Verified repair rate by condition">
        {rows.map((c) => (
          <div className="pg-vbar" role="listitem" key={c.id} title={`${c.label}: ${c.verified.n}/${c.verified.of}`}>
            <span className="v">{((c.verified.rate ?? 0) * 100).toFixed(1)}%</span>
            <span className={`b ${c.id === 'RC2' ? 'primary' : ''}`} style={{ height: `${((c.verified.rate ?? 0) / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <div className="pg-vbar-labels">
        {rows.map((c) => (
          <span key={c.id} title={c.label}>
            {SHORT[c.id] ?? c.id} <span style={{ fontWeight: 400 }}>{c.verified.n}/{c.verified.of}</span>
          </span>
        ))}
      </div>
    </>
  )
}

export const firstLine = (s: string | null | undefined): string | null => {
  if (!s) return null
  const t = s.trim().split('\n')[0]
  return t.length > 140 ? `${t.slice(0, 137)}…` : t
}
