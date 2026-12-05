import { exactTime } from '../shared/format'
import { EvidenceIds, LiveActivity, NA, Section } from './parts'
import type { WorkspaceView } from './view'

/** Left column: what failed (only facts present in the symptom and evidence) and the live audit activity. */
export function IncidentColumn({ v, polling }: { v: WorkspaceView; polling: boolean }) {
  const { report, events, facts } = v
  return (
      <div className="ws-left">
        <Section id="sec-summary" title="Incident details">
          <dl className="facts">
            <dt>Error type</dt>
            <dd>{facts.errorType ? <code className="err-type">{facts.errorType}</code> : NA}</dd>
            <dt>Message</dt>
            <dd className="prewrap">{facts.message ?? NA}</dd>
            <dt>Location</dt>
            <dd>{facts.location ? <code>{facts.location}</code> : NA}</dd>
            <dt>Function</dt>
            <dd>{facts.func ? <code>{facts.func}</code> : NA}</dd>
            <dt>Service</dt>
            <dd>{report.header.service ?? NA}</dd>
            <dt>Source</dt>
            <dd>
              {report.header.origin}
              {report.header.case_id ? ` · ${report.header.case_id}` : ''}
            </dd>
            <dt>Severity</dt>
            <dd>{NA}</dd>
            <dt>First seen</dt>
            <dd>{facts.firstSeen ? exactTime(facts.firstSeen) : exactTime(report.header.created_at)}</dd>
          </dl>
          <div className="pad desc">
            <div className="k">Description</div>
            {report.symptom ? <p className="symptom-box">{report.symptom}</p> : <p className="muted">No symptom recorded.</p>}
            <p className="small" style={{ margin: 0 }}>
              Symptom evidence: <EvidenceIds ids={report.symptom_evidence_ids} />
            </p>
          </div>
          <details className="fold">
            <summary>Stack trace</summary>
            {facts.stack ? <pre>{facts.stack.content}</pre> : <p className="muted">No stack trace in the collected evidence.</p>}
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

        <Section id="sec-activity" title="Live activity" aside={polling ? <span className="live-dot">live</span> : undefined}>
          <LiveActivity events={events} live={polling} />
        </Section>
      </div>
  )
}
