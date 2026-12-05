import { Icon, Time } from '../shared/ui'
import type { WorkflowStage } from './pipeline'

function Mark({ s, n }: { s: WorkflowStage; n: number }) {
  if (s.status === 'done') return <Icon name="check" size={13} />
  if (s.status === 'fail') return <Icon name="x" size={13} />
  if (s.status === 'warn') return <Icon name="alert" size={13} />
  if (s.status === 'active') return <span className="spinner" />
  return <>{n}</>
}

/** Live stage rail. Every status comes from deriveWorkflow (state + audit events + report); no timer-driven progress. */
export function WorkflowRail({ stages }: { stages: WorkflowStage[] }) {
  return (
    <ol className="wf" aria-label="Investigation workflow">
      {stages.map((s, i) => (
        <li key={s.key} className="wf-step" data-status={s.status} data-stage={s.key}>
          <span className="wf-dot" aria-hidden="true">
            <Mark s={s} n={i + 1} />
          </span>
          <div className="wf-body">
            <div className="wf-title">{s.title}</div>
            <div className="wf-status">{s.label}</div>
            {(s.detail || s.at) && (
              <div className="wf-meta">
                {s.detail}
                {s.detail && s.at ? ' · ' : ''}
                {s.at && <Time iso={s.at} />}
              </div>
            )}
          </div>
        </li>
      ))}
    </ol>
  )
}
