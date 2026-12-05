import { exactTime } from '../shared/format'
import { Icon, Pill } from '../shared/ui'
import { EvidenceIds, LiveActivity, NA, Section } from './parts'
import type { WorkspaceView } from './view'

/** Top of a stack trace: the innermost frames plus the exception line, as in the evidence (nothing reconstructed). */
function stackTop(text: string): string {
  const lines = text.split('\n').map((l) => l.trimEnd()).filter((l) => l.trim())
  return lines.slice(-4).join('\n')
}

/** Left column: what failed (only facts present in the symptom and evidence) and the live audit activity. */
export function IncidentColumn({ v, polling }: { v: WorkspaceView; polling: boolean }) {
  const { report, events, facts, rc } = v
  const detected = !!(facts.errorType || facts.message || report.symptom)
  return (
    <div className="ws-left">
      <Section
        id="sec-summary"
        title="Incident Details"
        className="inc-card"
        aside={detected ? <Pill tone="bad">Error Detected</Pill> : <Pill tone="none">No error text</Pill>}
      >
        <div className="inc-body">
          <h3 className="inc-type">{facts.errorType ?? 'Error type not available'}</h3>
          <p className="inc-msg">{facts.message ?? report.symptom ?? 'No message recorded.'}</p>
          <ul className="inc-rows">
            <li>
              <Icon name="target" size={16} />
              <div>
                <div className="k">Location</div>
                <div className="v mono">{facts.location ?? (facts.func ? facts.func : <span className="na">not available</span>)}</div>
              </div>
            </li>
            <li>
              <Icon name="code" size={16} />
              <div>
                <div className="k">Stack Trace (Top)</div>
                {facts.stack ? <pre className="stack-top">{stackTop(facts.stack.content)}</pre> : <div className="v na">No stack trace in the collected evidence.</div>}
              </div>
            </li>
            <li>
              <Icon name="bulb" size={16} />
              <div>
                <div className="k">Root Cause</div>
                <div className="v">
                  {rc.target ? (
                    <>
                      <code>{rc.cause_class ?? 'unclassified'}</code> in <code>{rc.target}</code>
                    </>
                  ) : rc.status === 'INCONCLUSIVE' ? (
                    'The agent abstained: no supported root cause.'
                  ) : rc.status === 'RUNTIME_DEPENDENCY' ? (
                    `Runtime dependency ${report.outcome.dependency ?? 'unknown'} is failing.`
                  ) : (
                    <span className="na">Not diagnosed yet</span>
                  )}
                </div>
              </div>
            </li>
            <li className="impact">
              <Icon name="info" size={16} />
              <div>
                <div className="k">Impact</div>
                <div className="v prewrap">{report.symptom ?? <span className="na">No symptom recorded.</span>}</div>
                <div className="small muted">
                  Evidence: <EvidenceIds ids={report.symptom_evidence_ids} />
                </div>
              </div>
            </li>
          </ul>
        </div>
        <details className="fold">
          <summary>More details</summary>
          <dl className="facts">
            <dt>Service</dt>
            <dd>{report.header.service ?? NA}</dd>
            <dt>Function</dt>
            <dd>{facts.func ? <code>{facts.func}</code> : NA}</dd>
            <dt>Source</dt>
            <dd>
              {report.header.origin}
              {report.header.case_id ? ` · ${report.header.case_id}` : ''}
            </dd>
            <dt>First seen</dt>
            <dd>{facts.firstSeen ? exactTime(facts.firstSeen) : exactTime(report.header.created_at)}</dd>
          </dl>
          {facts.stack && <pre>{facts.stack.content}</pre>}
        </details>
        <details className="fold">
          <summary>Logs ({facts.logs.length})</summary>
          {facts.logs.length === 0 ? (
            <p className="muted">No log evidence collected.</p>
          ) : (
            facts.logs.slice(0, 5).map((l) => (
              <pre key={l.id} title={l.id}>
                {l.content}
              </pre>
            ))
          )}
        </details>
      </Section>

      <Section id="sec-activity" title="Live Activity" className="act-card" aside={polling ? <Pill tone="ok">Live</Pill> : <Pill tone="none">Recorded</Pill>}>
        <LiveActivity events={events} live={polling} />
      </Section>
    </div>
  )
}
