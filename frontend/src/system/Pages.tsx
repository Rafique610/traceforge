import { useHealth } from '../health/HealthBadge'
import { EVENT_TEXT } from '../incidents/parts'
import { useApi, type SystemInfo } from '../insights/data'
import { BASE } from '../shared/api'
import { Empty, ErrorBox, Icon, Loading, PageHeader, Pill, Time } from '../shared/ui'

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

/** Settings: read-only view of how this console is configured. */
export function SettingsPage() {
  const theme = document.documentElement.getAttribute('data-theme') ?? 'system'
  return (
    <>
      <PageHeader title="Settings" sub="Read-only. Configuration is set at build and deploy time." />
      <section className="card page-narrow" aria-labelledby="set-h">
        <header>
          <h2 id="set-h">Console</h2>
        </header>
        <div className="pad">
          <dl className="kv">
            <dt>API base</dt>
            <dd>
              <code>{BASE}</code> <span className="muted">(VITE_API_URL at build time, default /api)</span>
            </dd>
            <dt>Theme</dt>
            <dd>
              <Pill tone="none">{theme}</Pill> <span className="muted">switch with the sun/moon button in the header</span>
            </dd>
            <dt>Live updates</dt>
            <dd>Investigation workspaces poll the API every 2 s while a run is in progress.</dd>
            <dt>Keyboard</dt>
            <dd>In the guided demo, ← and → move between steps.</dd>
            <dt>Fonts</dt>
            <dd>Inter and JetBrains Mono when installed locally, otherwise system fonts. Nothing is loaded from a CDN.</dd>
          </dl>
        </div>
      </section>
    </>
  )
}
