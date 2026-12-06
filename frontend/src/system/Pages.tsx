import { useHealth } from '../health/HealthBadge'
import { EVENT_TEXT } from '../incidents/parts'
import { useApi, type SystemInfo } from '../insights/data'
import { BASE } from '../shared/api'
import { Empty, ErrorBox, Icon, Loading, Pill, Time } from '../shared/ui'

/** Deployments & System: what this deployment is, from GET /health and GET /insights/system. */
export function DeploymentsPage() {
  const { state, health } = useHealth()
  const sys = useApi<SystemInfo>('/insights/system')
  const s = sys.data
  const origin = window.location.origin
  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Deployments &amp; System</h1>
          <div className="sub">What this deployment runs, as reported by its own API. Nothing here deploys code.</div>
        </div>
      </div>
      {sys.error && <ErrorBox onRetry={sys.reload}>Could not load the system snapshot: {sys.error}</ErrorBox>}
      <section className="card" aria-labelledby="dep-main" style={{ marginBottom: 16 }}>
        <div className="pg-health" style={{ padding: 20 }}>
          <span className={`mark ${state === 'ok' ? '' : state === 'loading' ? 'warn' : 'bad'}`}>
            <Icon name={state === 'ok' ? 'check' : 'alert'} size={20} />
          </span>
          <span style={{ flex: 1 }}>
            <strong id="dep-main">
              {s?.showcase ? 'Public showcase' : `Environment: ${s?.env ?? '…'}`}{' '}
              {s?.showcase && <Pill tone="info">Read-only</Pill>}
            </strong>
            <a href={origin} className="mono">
              {origin}
            </a>
            <span className="muted" style={{ display: 'block', fontSize: 13 }}>
              {s ? `${s.incidents_total} recorded investigations · ${s.model_calls_enabled ? `model calls enabled (${s.llm_provider})` : 'no model calls'}` : '…'}
            </span>
          </span>
        </div>
      </section>
      <div className="pg-kpis">
        <div className="pg-kpi">
          <div className="label">
            <Icon name="pulse" size={14} /> Health check
          </div>
          <div className="value">{state === 'loading' ? '…' : state === 'ok' ? 'OK' : state}</div>
          <div className="note">GET /health · db {health?.db ?? '—'}</div>
        </div>
        <div className="pg-kpi">
          <div className="label">
            <Icon name="code" size={14} /> Version
          </div>
          <div className="value mono" style={{ fontSize: 22 }}>{health?.version ?? s?.version ?? '—'}</div>
          <div className="note">Backend package version</div>
        </div>
        <div className="pg-kpi">
          <div className="label">
            <Icon name="shield" size={14} /> Write access
          </div>
          <div className="value" style={{ fontSize: 22 }}>{s ? (s.showcase ? 'Disabled' : 'Enabled') : '—'}</div>
          <div className="note">{s?.showcase ? 'Every POST, PUT, PATCH and DELETE returns 403' : 'Reviews and investigations can be submitted'}</div>
        </div>
        <div className="pg-kpi">
          <div className="label">
            <Icon name="database" size={14} /> Database
          </div>
          <div className="value" style={{ fontSize: 22 }}>{s?.db ?? '—'}</div>
          <div className="note">Retrieval: {s?.retrieval ?? '—'}</div>
        </div>
      </div>
      <div className="pg-grid2">
        <section className="card" aria-labelledby="dep-act">
          <header>
            <h2 id="dep-act">Recent activity</h2>
            <a className="link-sm" href="#/incidents">
              View all →
            </a>
          </header>
          {!s && !sys.error && <Loading label="Loading…" lines={3} />}
          {s && s.recent_events.length === 0 && <Empty title="No activity recorded" compact />}
          {s && s.recent_events.length > 0 && (
            <ul className="pg-feed">
              {s.recent_events.map((e, k) => (
                <li key={k}>
                  <span className="dot" />
                  <span>
                    {e.to_state ? (EVENT_TEXT[e.to_state] ?? e.to_state) : e.event_type.replace(/_/g, ' ')} <span className="muted mono">{e.incident_id.slice(0, 8)}</span>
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
        <section className="card" aria-labelledby="dep-how">
          <header>
            <h2 id="dep-how">How this deployment works</h2>
          </header>
          <div className="pad prose">
            <ul>
              <li>Frontend (Vite build) and API (FastAPI, mounted at <code>{BASE}</code>) are served by one Vercel project.</li>
              <li>
                {s?.showcase
                  ? 'The showcase seeds recorded D4 investigations into a fresh SQLite database at start-up; their ids are deterministic.'
                  : 'Investigations run against the local lab repository and the configured model provider.'}
              </li>
              <li>Approving a patch only records a hash-bound decision. TraceForge never merges or deploys a patch.</li>
            </ul>
            <p>
              <a href={`${BASE}/openapi.json`} target="_blank" rel="noreferrer">
                OpenAPI schema <Icon name="external" size={12} />
              </a>{' '}
              ·{' '}
              <a href={`${BASE}/health`} target="_blank" rel="noreferrer">
                Health JSON <Icon name="external" size={12} />
              </a>{' '}
              ·{' '}
              <a href={`${BASE}/insights/system`} target="_blank" rel="noreferrer">
                System JSON <Icon name="external" size={12} />
              </a>
            </p>
          </div>
        </section>
      </div>
    </>
  )
}

interface FrozenSettings {
  retrieval: {
    weights: Record<string, number>
    files: number
    off_service: number
    pool: number
    semantic_anchors: number
    semantic_hops: number
    evidence_hops: number
    embedding_model: string
    query_kinds: string[]
    context_reserve: number
    max_excerpt_lines: number
    source: string
  }
  diagnosis: { tool_budget: number; max_rejected: number; source: string }
  patch: { max_attempts: number; max_output_tokens: number; source: string }
  fingerprint: { sha256: string; files: number; rc1: string }
  opt_in: { env: string; what: string; status: string }[]
}

/** Settings: read-only. Console preferences plus the frozen pipeline configuration, read from the code
 *  by scripts/build_showcase_insights.py (GET /insights/settings) and the live mode (GET /insights/system). */
export function SettingsPage() {
  const theme = document.documentElement.getAttribute('data-theme') ?? 'system'
  const cfg = useApi<FrozenSettings>('/insights/settings')
  const sys = useApi<SystemInfo>('/insights/system')
  const c = cfg.data
  const s = sys.data
  const fpOk = c ? c.fingerprint.sha256 === c.fingerprint.rc1 : false
  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Settings</h1>
          <div className="sub">Read-only. Configuration is fixed at build and deploy time; the evaluated pipeline is frozen.</div>
        </div>
      </div>
      {cfg.error && <ErrorBox onRetry={cfg.reload}>Could not load the configuration snapshot: {cfg.error}</ErrorBox>}
      <div className="pg-grid2">
        <section className="card" aria-labelledby="set-dep">
          <header>
            <h2 id="set-dep">Deployment</h2>
            {s && <Pill tone={s.showcase ? 'info' : 'accent'}>{s.showcase ? 'Read-only showcase' : s.env}</Pill>}
          </header>
          <dl className="pg-kv" style={{ paddingTop: 12 }}>
            <dt>Environment</dt>
            <dd>{s?.env ?? '—'}</dd>
            <dt>Model calls</dt>
            <dd>{s ? (s.model_calls_enabled ? `enabled (${s.llm_provider})` : 'disabled') : '—'}</dd>
            <dt>Retrieval mode</dt>
            <dd>{s?.retrieval ?? '—'}</dd>
            <dt>Database</dt>
            <dd>{s?.db ?? '—'}</dd>
            <dt>Version</dt>
            <dd className="mono">{s?.version ?? '—'}</dd>
          </dl>
        </section>
        <section className="card" aria-labelledby="set-h">
          <header>
            <h2 id="set-h">Console</h2>
          </header>
          <dl className="pg-kv" style={{ paddingTop: 12 }}>
            <dt>API base</dt>
            <dd>
              <code>{BASE}</code> <span className="muted">(VITE_API_URL at build time)</span>
            </dd>
            <dt>Theme</dt>
            <dd>
              <Pill tone="none">{theme}</Pill> <span className="muted">sun/moon button in the header</span>
            </dd>
            <dt>Live updates</dt>
            <dd>Workspaces poll every 2 s while a run is in progress.</dd>
            <dt>Keyboard</dt>
            <dd>← and → move between Guided Demo steps.</dd>
            <dt>Fonts</dt>
            <dd>Local Inter and JetBrains Mono, else system fonts; nothing from a CDN.</dd>
          </dl>
        </section>
        <section className="card" aria-labelledby="set-ret">
          <header>
            <h2 id="set-ret">Retrieval (frozen)</h2>
            <span className="meta mono">{c?.retrieval.source}</span>
          </header>
          {!c && !cfg.error && <Loading label="Loading…" lines={4} />}
          {c && (
            <dl className="pg-kv" style={{ paddingTop: 12 }}>
              <dt>Score weights</dt>
              <dd className="mono">{Object.entries(c.retrieval.weights).map(([k, v]) => `${k} ${v}`).join(' · ')}</dd>
              <dt>Embedding</dt>
              <dd>{c.retrieval.embedding_model}; query = {c.retrieval.query_kinds.join(' + ')} evidence</dd>
              <dt>Graph walk</dt>
              <dd>
                {c.retrieval.evidence_hops} hops from evidence anchors; {c.retrieval.semantic_hops} hops from the top {c.retrieval.semantic_anchors}{' '}
                semantic anchors
              </dd>
              <dt>Narrowing</dt>
              <dd>
                best {c.retrieval.files} files; off-service penalty {c.retrieval.off_service}; candidate pool {c.retrieval.pool}
              </dd>
              <dt>Context packing</dt>
              <dd>
                ≤ {c.retrieval.max_excerpt_lines} lines per excerpt; {c.retrieval.context_reserve * 100}% of the budget reserved for tool reads
              </dd>
            </dl>
          )}
        </section>
        <section className="card" aria-labelledby="set-diag">
          <header>
            <h2 id="set-diag">Diagnosis, patch and reproducibility</h2>
          </header>
          {c && (
            <dl className="pg-kv" style={{ paddingTop: 12 }}>
              <dt>Diagnosis budget</dt>
              <dd>
                {c.diagnosis.tool_budget} valid tool calls; at most {c.diagnosis.max_rejected} rejected calls
              </dd>
              <dt>Patch attempts</dt>
              <dd>
                up to {c.patch.max_attempts}; output cap {c.patch.max_output_tokens.toLocaleString()} tokens
              </dd>
              <dt>Code fingerprint</dt>
              <dd>
                <span className="mono">{c.fingerprint.sha256.slice(0, 16)}…</span>{' '}
                <Pill tone={fpOk ? 'ok' : 'warn'}>{fpOk ? 'matches RC1' : 'differs from RC1'}</Pill>
                <span className="muted" style={{ display: 'block', fontSize: 12 }}>
                  SHA-256 over the {c.fingerprint.files} pipeline files the evaluation froze
                </span>
              </dd>
            </dl>
          )}
        </section>
      </div>
      {c && (
        <section className="card" aria-labelledby="set-opt" style={{ marginTop: 16 }}>
          <header>
            <h2 id="set-opt">Experimental switches (off by default)</h2>
          </header>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Switch</th>
                  <th>What it does</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {c.opt_in.map((o) => (
                  <tr key={o.env}>
                    <td>
                      <code>{o.env}</code>
                    </td>
                    <td>{o.what}</td>
                    <td className="cell-wrap">{o.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  )
}
