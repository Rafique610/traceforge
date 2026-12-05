import { useEffect, useMemo, useState } from 'react'
import { useHealth } from '../health/HealthBadge'
import { BASE, apiGet, errorMessage } from '../shared/api'
import type { LabCaseList } from '../shared/types'
import { Empty, ErrorBox, Icon, Loading, PageHeader, Pill } from '../shared/ui'

/** Repository: the indexed lab services, taken from GET /lab-cases (id + service only, never the answer). */
export function RepositoryPage() {
  const [data, setData] = useState<LabCaseList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [key, setKey] = useState(0)

  useEffect(() => {
    let live = true
    setError(null)
    setData(null)
    apiGet<LabCaseList>('/lab-cases')
      .then((d) => live && setData(d))
      .catch((e) => live && setError(errorMessage(e)))
    return () => {
      live = false
    }
  }, [key])

  const services = useMemo(() => {
    const m = new Map<string, string[]>()
    for (const c of data?.cases ?? []) m.set(c.service, [...(m.get(c.service) ?? []), c.case_id])
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [data])

  return (
    <>
      <PageHeader
        title="Repository"
        sub="The lab services TraceForge indexes and investigates. Retrieval runs against a locked snapshot of this code."
      />
      <div className="grid-2">
        <section className="card" aria-labelledby="repo-svc">
          <header>
            <h2 id="repo-svc">Lab services</h2>
            {data && <span className="muted">{services.length} services · {data.cases.length} lab bugs</span>}
          </header>
          {error && (
            <div className="pad">
              <ErrorBox onRetry={() => setKey((k) => k + 1)}>Could not load the lab services: {error}</ErrorBox>
            </div>
          )}
          {!data && !error && <Loading label="Loading lab services…" />}
          {data && !data.configured && (
            <Empty title="No dataset manifest is configured">
              <p>Set TRACEFORGE_MANIFEST on the server to list the lab services and their bugs.</p>
            </Empty>
          )}
          {data && data.configured && services.length === 0 && <Empty title="The manifest lists no lab bugs" />}
          {services.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Service</th>
                    <th className="num">Lab bugs</th>
                    <th className="hide-sm">Case ids</th>
                  </tr>
                </thead>
                <tbody>
                  {services.map(([svc, ids]) => (
                    <tr key={svc}>
                      <td>
                        <span className="svc">
                          <Icon name="server" size={14} />
                          <span className="mono">{svc}</span>
                        </span>
                      </td>
                      <td className="num">{ids.length}</td>
                      <td className="hide-sm cell-wrap">
                        <span className="muted mono">{ids.slice(0, 4).join(', ')}{ids.length > 4 ? ` +${ids.length - 4} more` : ''}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        <section className="card" aria-labelledby="repo-idx">
          <header>
            <h2 id="repo-idx">Index and graph</h2>
          </header>
          <div className="pad prose">
            <p>
              The API does not expose index or graph statistics yet, so none are shown here. What each investigation records is
              visible on its workspace:
            </p>
            <ul>
              <li>
                <strong>Snapshot</strong>: the base SHA the code was locked at (state SNAPSHOT_LOCKED).
              </li>
              <li>
                <strong>Hybrid retrieval</strong>: per-hit scores for embedding similarity (<code>cos</code>), the evidence graph
                and the semantic graph, with hop counts.
              </li>
              <li>
                <strong>Provenance</strong>: every evidence item carries its SHA-256 and a static/runtime label.
              </li>
            </ul>
          </div>
        </section>
      </div>
    </>
  )
}

/** Deployments: what this API reports about itself (GET /health), plus the showcase-mode behaviour. */
export function DeploymentsPage() {
  const { state, health } = useHealth()
  return (
    <>
      <PageHeader title="Deployments" sub="The API this console talks to, as reported by its health endpoint." />
      <div className="grid-2e">
        <section className="card" aria-labelledby="dep-api">
          <header>
            <h2 id="dep-api">API service</h2>
            <span className={`badge badge-${state}`}>{state === 'loading' ? 'checking' : state}</span>
          </header>
          {state === 'loading' ? (
            <Loading label="Checking API…" lines={3} />
          ) : state === 'unreachable' ? (
            <div className="pad">
              <ErrorBox>The API at {BASE} did not answer GET /health.</ErrorBox>
            </div>
          ) : (
            <div className="pad">
              <dl className="kv">
                <dt>Base URL</dt>
                <dd className="mono">{BASE}</dd>
                <dt>Status</dt>
                <dd>{health?.status ?? '—'}</dd>
                <dt>Database</dt>
                <dd>{health?.db ?? '—'}</dd>
                <dt>Version</dt>
                <dd className="mono">{health?.version ?? '—'}</dd>
              </dl>
            </div>
          )}
        </section>
        <section className="card" aria-labelledby="dep-mode">
          <header>
            <h2 id="dep-mode">Write access</h2>
          </header>
          <div className="pad prose">
            <p>
              A deployment can run as a <strong>read-only public showcase</strong>. It then answers every write (new investigation,
              guidance, review) with HTTP 403, and this console shows:
            </p>
            <div className="notice warn-box" role="note">
              Read-only public showcase: actions are disabled on this deployment
            </div>
            <p className="muted">
              The health endpoint does not report the mode, so it is detected on the first refused action. Nothing in TraceForge
              deploys a patch: approval only records a decision.
            </p>
            <p>
              <a href={`${BASE}/openapi.json`} target="_blank" rel="noreferrer">
                OpenAPI schema <Icon name="external" size={12} />
              </a>{' '}
              ·{' '}
              <a href={`${BASE}/health`} target="_blank" rel="noreferrer">
                Health JSON <Icon name="external" size={12} />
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
            <dt>Fonts</dt>
            <dd>Inter and JetBrains Mono when installed locally, otherwise system fonts. Nothing is loaded from a CDN.</dd>
          </dl>
        </div>
      </section>
    </>
  )
}
