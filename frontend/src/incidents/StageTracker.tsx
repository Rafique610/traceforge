import { Icon, type IconName } from '../shared/ui'
import type { WorkflowStage } from './pipeline'

/** Short labels and icons for the nine revised-architecture stages (keys from deriveWorkflow). */
const LOOK: Record<string, { label: string; icon: IconName }> = {
  intake: { label: 'Incident Intake', icon: 'alert' },
  anchor: { label: 'Semantic Anchors', icon: 'anchor' },
  evidence: { label: 'Retrieval', icon: 'search' },
  graph: { label: 'Graph-Guided Retrieval', icon: 'graph' },
  ranking: { label: 'Evidence Ranking', icon: 'trophy' },
  diagnosis: { label: 'Diagnosis', icon: 'stethoscope' },
  patch: { label: 'Patch Generation', icon: 'code' },
  sandbox: { label: 'Sandbox Tests', icon: 'shield' },
  review: { label: 'Review', icon: 'check-circle' },
}

function Mark({ s }: { s: WorkflowStage }) {
  const look = LOOK[s.key]
  if (s.status === 'done') return <Icon name="check" size={16} />
  if (s.status === 'fail') return <Icon name="x" size={16} />
  if (s.status === 'warn') return <Icon name="alert" size={16} />
  return <Icon name={look?.icon ?? 'pulse'} size={17} />
}

/**
 * Horizontal stage tracker. Every status comes from deriveWorkflow (state + audit events + report);
 * nothing advances on a timer. The status line under each label is the real backend signal.
 */
export function StageTracker({ stages }: { stages: WorkflowStage[] }) {
  return (
    <ol className="tracker" aria-label="Investigation workflow">
      {stages.map((s) => {
        const look = LOOK[s.key]
        const tip = [s.title, s.label, s.detail].filter(Boolean).join(' · ')
        return (
          <li key={s.key} className="tr-step" data-status={s.status} data-stage={s.key} title={tip}>
            <span className="tr-dot" aria-hidden="true">
              <Mark s={s} />
            </span>
            <span className="tr-label">{look?.label ?? s.title}</span>
            <span className="tr-status">{s.label}</span>
          </li>
        )
      })}
    </ol>
  )
}
