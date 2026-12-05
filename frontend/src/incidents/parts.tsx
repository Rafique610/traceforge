import { useState, type ReactNode } from 'react'
import type { AuditEvent, EvidenceItem, Report } from '../shared/types'
import { Empty, Time } from '../shared/ui'

// Small presentational helpers of the investigation workspace (IncidentDetail).

export function scrollToEvidence(id: string) {
  // The evidence list lives in a centre tab: ask the workspace to show it first.
  window.dispatchEvent(new CustomEvent('tf-show-evidence'))
  setTimeout(() => {
    const el = document.getElementById(`ev-${id}`)
    if (!el) return
    el.closest('details')?.setAttribute('open', '')
    el.querySelector('details')?.setAttribute('open', '')
    el.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
    el.classList.add('flash')
    setTimeout(() => el.classList.remove('flash'), 1800)
  }, 30)
}

export function EvidenceIds({ ids }: { ids: string[] }) {
  if (ids.length === 0) return <span className="muted">none</span>
  return (
    <span className="ids">
      {ids.map((id) => (
        <button key={id} type="button" className="link mono" onClick={() => scrollToEvidence(id)}>
          {id}
        </button>
      ))}
    </span>
  )
}

export function Section({ id, title, children, aside, className = '' }: { id: string; title: string; children: ReactNode; aside?: ReactNode; className?: string }) {
  return (
    <section id={id} className={`card section-anchor ${className}`} aria-labelledby={`${id}-h`}>
      <header>
        <h2 id={`${id}-h`}>{title}</h2>
        {aside}
      </header>
      {children}
    </section>
  )
}

export const val = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v))

export function testLabel(t: Record<string, unknown>): { name: string; outcome: string | null } {
  const name = t.name ?? t.nodeid ?? t.test ?? t.id
  const outcome = t.outcome ?? t.status ?? (typeof t.passed === 'boolean' ? (t.passed ? 'passed' : 'failed') : undefined)
  if (name !== undefined) return { name: val(name), outcome: outcome !== undefined ? val(outcome) : null }
  return { name: JSON.stringify(t), outcome: null }
}

export const outcomeTone = (o: string) =>
  /^(pass|passed|ok|success|verified)/i.test(o) ? 'tag-ok' : /^(fail|error|reject|unverified)/i.test(o) ? 'tag-bad' : ''

export function groupByKind(evidence: EvidenceItem[]): [string, EvidenceItem[]][] {
  const m = new Map<string, EvidenceItem[]>()
  for (const e of evidence) m.set(e.kind, [...(m.get(e.kind) ?? []), e])
  return [...m.entries()]
}

export const EVENT_TEXT: Record<string, string> = {
  SNAPSHOT_LOCKED: 'Locked the code snapshot',
  EVIDENCE_COLLECTED: 'Collected evidence',
  CONTEXT_RETRIEVED: 'Retrieved code context',
  DIAGNOSED: 'Diagnosed a root cause',
  INCONCLUSIVE: 'Abstained: evidence inconclusive',
  PATCH_PROPOSED: 'Proposed a patch',
  VALIDATING: 'Running sandbox tests',
  VERIFIED: 'Sandbox tests passed',
  UNVERIFIED: 'Sandbox tests failed',
  REVIEW_PENDING: 'Ready for engineer review',
  REVIEWED: 'Engineer review recorded',
  CLOSED: 'Closed',
}

/** One-line human description of an audit event; counts come from its payload when present. */
export function eventText(e: AuditEvent): { text: string; tone: 'ok' | 'bad' | 'warn' | 'info' } {
  if (e.event_type === 'investigation_failed') {
    const err = typeof e.payload.error === 'string' ? e.payload.error : 'error'
    return { text: `Investigation failed (${err})`, tone: 'bad' }
  }
  const base = e.to_state ? (EVENT_TEXT[e.to_state] ?? e.to_state) : e.event_type.replace(/_/g, ' ')
  const n = (k: string) => (typeof e.payload[k] === 'number' ? (e.payload[k] as number) : null)
  let extra = ''
  if (e.to_state === 'EVIDENCE_COLLECTED' && n('items') != null) extra = `: ${n('items')} items`
  if (e.to_state === 'CONTEXT_RETRIEVED' && n('hits') != null) extra = `: ${n('hits')} hits`
  if (e.to_state === 'DIAGNOSED' && typeof e.payload.cause_class === 'string') extra = `: ${e.payload.cause_class}`
  const tone = e.to_state === 'UNVERIFIED' ? 'bad' : e.to_state === 'INCONCLUSIVE' ? 'warn' : e.to_state === 'VERIFIED' ? 'ok' : 'info'
  return { text: base + extra, tone }
}

/** Offset from the first event as HH:MM:SS (the run clock shown in Live activity). */
export function clock(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return '00:00:00'
  const t = Math.floor(ms / 1000)
  return [Math.floor(t / 3600), Math.floor((t % 3600) / 60), t % 60].map((n) => String(n).padStart(2, '0')).join(':')
}

export function LiveActivity({ events, live }: { events: AuditEvent[] | null; live: boolean }) {
  // Events newer than what was on screen at first render get a one-off highlight.
  const [seen] = useState(() => Math.max(0, ...(events ?? []).map((e) => e.id)))
  if (!events) return <p className="muted pad">The audit trail could not be loaded.</p>
  if (events.length === 0) return <Empty title="No activity yet" compact>Events appear here as the investigation runs.</Empty>
  const ordered = [...events].sort((a, b) => b.id - a.id)
  const t0 = Math.min(...events.map((e) => new Date(e.created_at).getTime()).filter((t) => !Number.isNaN(t)))
  return (
    <ol className="activity" aria-label="Live activity" aria-live={live ? 'polite' : undefined}>
      {ordered.map((e) => {
        const t = eventText(e)
        return (
          <li key={e.id} data-tone={t.tone} className={e.id > seen ? 'fresh' : undefined}>
            <span className="a-dot" aria-hidden="true" />
            <div>
              <div className="a-text">{t.text}</div>
              <div className="a-meta muted">
                <span className="a-clock mono" title="Time since the first recorded event">
                  {clock(new Date(e.created_at).getTime() - t0)}
                </span>{' '}
                · {e.actor} · <Time iso={e.created_at} />
              </div>
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export function reviewBadge(report: Report, state: string): { label: string; tone: 'ok' | 'bad' | 'warn' | 'info' | 'none' } {
  const d = report.review?.decision
  if (d === 'approve') return { label: 'Approved', tone: 'ok' }
  if (d === 'reject') return { label: 'Rejected', tone: 'bad' }
  if (d === 'changes_requested') return { label: 'Changes requested', tone: 'warn' }
  if (state === 'REVIEW_PENDING') return { label: 'Pending review', tone: 'info' }
  return { label: 'Review not open', tone: 'none' }
}

export function testsBadge(report: Report, state: string): { label: string; tone: 'ok' | 'bad' | 'info' | 'none' } {
  const last = report.validation_runs[report.validation_runs.length - 1]
  if (state === 'VALIDATING') return { label: 'Tests running', tone: 'info' }
  if (last) return last.failed > 0 || /fail|error/i.test(last.outcome) ? { label: 'Tests failed', tone: 'bad' } : { label: 'Tests passed', tone: 'ok' }
  if (state === 'VERIFIED') return { label: 'Tests passed', tone: 'ok' }
  if (state === 'UNVERIFIED') return { label: 'Tests failed', tone: 'bad' }
  return { label: 'Tests not run', tone: 'none' }
}

export const pickStr = (payloads: Record<string, unknown>[], keys: string[]): string | null => {
  for (const p of payloads) for (const k of keys) if (typeof p[k] === 'string' && p[k]) return p[k] as string
  return null
}

export const NA = <span className="na">not available</span>
