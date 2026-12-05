import { StateBadge } from '../shared/StateBadge'
import type { EvidenceItem, Incident } from '../shared/types'
import { Icon, Pill, Time } from '../shared/ui'
import { DevFields } from './DevFields'
import { EvidenceIds, NA, Section, val } from './parts'
import type { WorkspaceView } from './view'

const base = (p: string) => p.split('/').pop() ?? p

/** One line per cited evidence item, from its stored kind and location only. */
function evidenceLine(e: EvidenceItem | undefined, id: string): string {
  if (!e) return id
  const where = e.path ? ` at ${base(e.path)}${e.line != null ? `:${e.line}` : ''}` : e.service ? ` from ${e.service}` : ''
  return `${e.kind.replace(/_/g, ' ')}${where}`
}

function confidenceOf(payloads: Record<string, unknown>[]): string | null {
  for (const p of payloads) if (typeof p.confidence === 'string' && p.confidence) return p.confidence
  return null
}

/** Right column: diagnosis (model output, with its evidence) and repository/run context. */
export function ContextColumn({ v, incident }: { v: WorkspaceView; incident: Incident }) {
  const { report, rc, u, rationale, supporting, contradicting, abstainReason, diagPayloads, nextSteps, evidence } = v
  const byId = new Map(evidence.map((e) => [e.id, e]))
  const conf = confidenceOf(diagPayloads)
  const statusPill =
    rc.status === 'SUPPORTED' ? (
      <Pill tone="ok">{conf ? `${conf[0].toUpperCase()}${conf.slice(1)} Confidence` : 'Supported'}</Pill>
    ) : rc.status === 'INCONCLUSIVE' ? (
      <Pill tone="warn">Abstained</Pill>
    ) : rc.status === 'RUNTIME_DEPENDENCY' ? (
      <Pill tone="info">Runtime dependency</Pill>
    ) : (
      <Pill tone="none">Not diagnosed</Pill>
    )
  const cost = u('cost_usd') ? `$${u('cost_usd')}` : u('cost')
  const tokens = u('tokens') ?? (u('tokens_in') || u('tokens_out') ? `${u('tokens_in') ?? '—'} in · ${u('tokens_out') ?? '—'} out` : null)
  return (
    <aside className="ws-right" aria-label="Investigation context">
      <section id="sec-diagnosis" className="card section-anchor diag-card" aria-labelledby="sec-diagnosis-h">
        <header>
          <span className={`diag-mark diag-${rc.status.toLowerCase()}`} aria-hidden="true">
            <Icon name={rc.status === 'SUPPORTED' ? 'check' : rc.status === 'NOT_DIAGNOSED' ? 'clock' : 'alert'} size={14} />
          </span>
          <h2 id="sec-diagnosis-h">Diagnosis</h2>
          {statusPill}
        </header>
        <div className="pad diag-body">
          <p className="diag-rc">
            <strong>Root cause:</strong>{' '}
            {rc.target ? (
              <>
                <code>{rc.cause_class ?? 'unclassified'}</code> in <code>{rc.target}</code>
              </>
            ) : abstainReason ? (
              `none supported (${abstainReason}).`
            ) : (
              <span className="na">not diagnosed</span>
            )}
          </p>
          {rationale && <p className="diag-why prewrap">{rationale}</p>}
          <div className="diag-ev">
            <strong>Evidence:</strong>
            {supporting.length === 0 ? (
              <p className="muted small">No supporting evidence cited.</p>
            ) : (
              <ul>
                {supporting.slice(0, 5).map((id) => (
                  <li key={id}>
                    {evidenceLine(byId.get(id), id)} <EvidenceIds ids={[id]} />
                  </li>
                ))}
                {supporting.length > 5 && <li className="muted">+{supporting.length - 5} more</li>}
              </ul>
            )}
          </div>
          <div className="diag-next">
            <Icon name="chevron-right" size={18} />
            <div>
              <strong>Next Steps</strong>
              {nextSteps.map((s) => (
                <p key={s}>{s}</p>
              ))}
            </div>
          </div>
          <details className="more">
            <summary>Uncertainty, hypotheses ({report.hypotheses.length}) and model usage</summary>
            <span className="tag">model output</span>
            {contradicting.length > 0 && (
              <p>
                Contradicting: <EvidenceIds ids={contradicting} />
              </p>
            )}
            {report.outcome.missing_evidence.length > 0 && <p>Missing evidence: {report.outcome.missing_evidence.join('; ')}</p>}
            <p className="muted">{report.limitations || 'The report states no limitations.'}</p>
            <DevFields payloads={diagPayloads} />
            {report.hypotheses.length > 0 && (
              <ul className="hyp">
                {report.hypotheses.map((h, i) => (
                  <li key={i}>
                    <code>{h.cause_class ?? 'unclassified'}</code>
                    {h.target && (
                      <>
                        {' '}
                        on <code>{h.target}</code>
                      </>
                    )}
                    <div>
                      Supporting: <EvidenceIds ids={h.supporting_ids} />
                    </div>
                    <div>
                      Contradicting: <EvidenceIds ids={h.contradicting_ids} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
            {report.model_usage && (
              <dl className="kv">
                {Object.entries(report.model_usage).map(([k, x]) => (
                  <div key={k} className="kvrow">
                    <dt>{k.replace(/_/g, ' ')}</dt>
                    <dd>{val(x)}</dd>
                  </div>
                ))}
              </dl>
            )}
          </details>
        </div>
      </section>

      <Section id="sec-context" title="Repository Context" className="repo-card">
        <dl className="ctx">
          <dt>
            <Icon name="repo" size={14} /> Repository
          </dt>
          <dd>{report.header.service ? `lab services / ${report.header.service}` : 'lab services'}</dd>
          <dt>
            <Icon name="branch" size={14} /> Snapshot
          </dt>
          <dd>{report.header.base_sha ? <code>{report.header.base_sha.slice(0, 12)}</code> : NA}</dd>
          <dt>
            <Icon name="layers" size={14} /> Model
          </dt>
          <dd>{u('model') ?? u('model_id') ?? NA}</dd>
          <dt>
            <Icon name="server" size={14} /> Provider
          </dt>
          <dd>{u('provider') ?? NA}</dd>
          <dt>
            <Icon name="pulse" size={14} /> Tokens
          </dt>
          <dd>{tokens ?? NA}</dd>
          <dt>
            <Icon name="chart" size={14} /> Cost (this run)
          </dt>
          <dd>{cost ?? NA}</dd>
          <dt>
            <Icon name="flask" size={14} /> Case
          </dt>
          <dd>{report.header.case_id ? <code>{report.header.case_id}</code> : NA}</dd>
          <dt>
            <Icon name="clock" size={14} /> Status
          </dt>
          <dd>
            <StateBadge state={incident.state} /> <span className="small muted"><Time iso={incident.updated_at} /></span>
          </dd>
        </dl>
      </Section>
    </aside>
  )
}
