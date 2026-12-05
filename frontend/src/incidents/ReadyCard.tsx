import { Icon } from '../shared/ui'
import type { WorkspaceView } from './view'

/** Status card beside Evidence Sources; text follows the real state and test result. */
export function ReadyCard({ v, state }: { v: WorkspaceView; state: string }) {
  const { patch, tb, report, polling } = v
  const [tone, icon, title, text]: [string, 'check-circle' | 'alert' | 'clock' | 'x', string, string] = report.review
    ? ['ok', 'check-circle', `Review recorded: ${report.review.decision.replace('_', ' ')}`, 'Nothing is deployed automatically; applying the change is manual.']
    : polling
      ? ['info', 'clock', 'Investigation in progress', 'Stages update from the audit trail every 2 s.']
      : state === 'REVIEW_PENDING' && patch
        ? [tb.tone === 'bad' ? 'warn' : 'ok', tb.tone === 'bad' ? 'alert' : 'check-circle', 'Patch is ready for review', `${tb.label}. Read the diff, then approve, reject or request changes.`]
        : state === 'REVIEW_PENDING'
          ? ['warn', 'alert', 'Diagnosis ready for review', 'No patch was proposed; review the diagnosis or abstention.']
          : state === 'INCONCLUSIVE'
            ? ['warn', 'alert', 'Agent abstained', 'Add the missing evidence as guidance, then re-investigate.']
            : state === 'CREATED'
              ? ['info', 'clock', 'Not investigated yet', 'Start the investigation when ready.']
              : ['none', 'clock', state.replace(/_/g, ' ').toLowerCase(), 'No action is open in this state.']
  return (
    <section className="card ready-card" data-tone={tone} aria-label="Investigation status">
      <span className="ready-mark" aria-hidden="true">
        <Icon name={icon} size={22} />
      </span>
      <div>
        <strong>{title}</strong>
        <p>{text}</p>
      </div>
    </section>
  )
}
