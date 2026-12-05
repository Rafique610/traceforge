import { StateBadge } from '../shared/StateBadge'
import type { Incident } from '../shared/types'
import { Icon, Pill, Time } from '../shared/ui'
import { DevFields } from './DevFields'
import { HitPath } from './HitPath'
import { EvidenceIds, NA, Section, val } from './parts'
import { ProvenanceTag } from './provenance'
import type { WorkspaceView } from './view'

/** Right column: compact context, diagnosis (model output) and retrieved evidence sources. */
export function ContextColumn({ v, incident }: { v: WorkspaceView; incident: Incident }) {
  const { report, rc, u, rationale, supporting, contradicting, abstainReason, diagPayloads, nextSteps, hits, ranked, withPath } = v
  return (
      <aside className="ws-right" aria-label="Investigation context">
        <Section id="sec-context" title="Context">
          <dl className="facts compact">
            <dt>Repository</dt>
            <dd>{report.header.service ? `lab services / ${report.header.service}` : 'lab services'}</dd>
            <dt>Commit</dt>
            <dd>{report.header.base_sha ? <code>{report.header.base_sha.slice(0, 12)}</code> : NA}</dd>
            <dt>Status</dt>
            <dd>
              <StateBadge state={incident.state} />
            </dd>
            <dt>Model</dt>
            <dd>{u('model') ?? u('model_id') ?? NA}</dd>
            <dt>Provider</dt>
            <dd>{u('provider') ?? NA}</dd>
            <dt>Tokens</dt>
            <dd>
              {u('tokens') ?? (u('tokens_in') || u('tokens_out') ? `${u('tokens_in') ?? '—'} in · ${u('tokens_out') ?? '—'} out` : NA)}
            </dd>
            <dt>Cost</dt>
            <dd>{u('cost_usd') ? `$${u('cost_usd')}` : u('cost') ?? NA}</dd>
            {report.header.case_id && (
              <>
                <dt>Case id</dt>
                <dd>
                  <code>{report.header.case_id}</code>
                </dd>
              </>
            )}
            <dt>Updated</dt>
            <dd>
              <Time iso={incident.updated_at} />
            </dd>
          </dl>
        </Section>

        <Section
          id="sec-diagnosis"
          title="Root cause"
          aside={
            <Pill tone={rc.status === 'SUPPORTED' ? 'ok' : rc.status === 'INCONCLUSIVE' ? 'warn' : rc.status === 'RUNTIME_DEPENDENCY' ? 'info' : 'none'}>
              {rc.status === 'NOT_DIAGNOSED' ? 'Not diagnosed' : rc.status === 'INCONCLUSIVE' ? 'Abstained' : rc.status.replace(/_/g, ' ').toLowerCase()}
            </Pill>
          }
        >
          <div className="pad">
            <div className="gen-label">
              <span className="tag">model output</span>
            </div>
            <dl className="kv stack">
              <dt>Class</dt>
              <dd>{rc.cause_class ? <code>{rc.cause_class}</code> : '—'}</dd>
              <dt>Target</dt>
              <dd>{rc.target ? <code>{rc.target}</code> : '—'}</dd>
              <dt>Explanation</dt>
              <dd className="prewrap">{rationale ?? <span className="muted">No rationale recorded.</span>}</dd>
              <dt>Supporting evidence</dt>
              <dd>
                <EvidenceIds ids={supporting} />
              </dd>
              <dt>What remains uncertain</dt>
              <dd>
                {contradicting.length > 0 && (
                  <div>
                    Contradicting: <EvidenceIds ids={contradicting} />
                  </div>
                )}
                {abstainReason && <div>Abstention reason: {abstainReason}</div>}
                {rc.status === 'RUNTIME_DEPENDENCY' && <div>Runtime dependency {report.outcome.dependency ?? 'unknown'} is failing; nothing to patch in code.</div>}
                {report.outcome.missing_evidence.length > 0 && <div>Missing evidence: {report.outcome.missing_evidence.join('; ')}</div>}
                <div className="muted">{report.limitations || 'The report states no limitations.'}</div>
              </dd>
            </dl>
            <DevFields payloads={diagPayloads} />
            <details className="more">
              <summary>Hypotheses ({report.hypotheses.length}) and model usage</summary>
              {report.hypotheses.length === 0 ? (
                <p className="muted">No hypotheses recorded.</p>
              ) : (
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
              {report.model_usage ? (
                <dl className="kv">
                  {Object.entries(report.model_usage).map(([k, v]) => (
                    <div key={k} className="kvrow">
                      <dt>{k.replace(/_/g, ' ')}</dt>
                      <dd>{val(v)}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <p className="muted">No model usage recorded.</p>
              )}
            </details>
          </div>
        </Section>

        <Section id="sec-next" title="Next steps">
          <ol className="next">
            {nextSteps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </Section>

        <Section
          id="sec-retrieval"
          title="Evidence sources"
          aside={hits != null ? <span className="muted small">{hits} hit{hits === 1 ? '' : 's'}</span> : undefined}
        >
          <div className="retrieved">
            {ranked.length > 0 ? (
              <HitPath hits={ranked} snapshot={report.header.base_sha} />
            ) : (
              <div className="pad">
                {hits == null && <p className="muted">No retrieval event recorded for this incident.</p>}
                <p className="muted" style={{ margin: 0 }}>
                  The retrieved snippets themselves are not exposed by the API yet, so only the hit count is shown.
                </p>
              </div>
            )}
            {withPath.length > 0 && (
              <div className="code-locs">
                <h3 className="mini-h">Locations cited by evidence</h3>
                <ul>
                  {withPath.map((e) => (
                    <li key={e.id}>
                      <Icon name="file" size={13} />
                      <code>
                        {e.path}
                        {e.line != null ? `:${e.line}` : ''}
                      </code>
                      <span className="tag">{e.kind}</span>
                      <ProvenanceTag item={e} />
                      <EvidenceIds ids={[e.id]} />
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </Section>
      </aside>
  )
}
