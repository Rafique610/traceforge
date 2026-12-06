import { useCallback, useEffect, useState } from 'react'
import { ApiError, SHOWCASE_NOTICE, apiGet, apiPost, errorMessage, isShowcase } from '../shared/api'
import { DiffView } from '../shared/DiffView'
import { exactTime } from '../shared/format'
import { useToast } from '../shared/toast'
import type { AuditEvent } from '../shared/types'
import { CopyButton, Icon, Pill } from '../shared/ui'

/** One request as GET /incidents/{id}/permissions returns it (backend: permission_api.py). */
export interface PermissionRow {
  request: {
    id: string
    kind: 'config_key' | 'file_write'
    action: string
    service: string
    files: string[]
    config_key: string | null
    reason: string
    evidence: { id: string; kind: string; excerpt: string }[]
    intended_change: string
    dependencies: string[]
    safety: string[]
    binding: Record<string, unknown>
  }
  request_sha256: string
  status: 'pending' | 'approved' | 'rejected' | 'expired'
  requested_at: string
  decision: { by: string; note: string; at: string } | null
}

const TONE = { pending: 'warn', approved: 'ok', rejected: 'bad', expired: 'none' } as const
const LABEL = { pending: 'Awaiting your decision', approved: 'Approved', rejected: 'Rejected', expired: 'Expired (treated as rejected)' } as const

const permissionEvents = (events: AuditEvent[] | null) => (events ?? []).filter((e) => e.event_type.startsWith('permission_')).length

/**
 * Scope-expansion requests raised by the agent (agent/permissions.py). Rendered only when the
 * incident has at least one; refreshes whenever a permission event appears in the audit trail.
 */
export function PermissionPanel({ incidentId, events, onChanged }: { incidentId: string; events: AuditEvent[] | null; onChanged: () => void }) {
  const [rows, setRows] = useState<PermissionRow[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const n = permissionEvents(events)

  const load = useCallback(async () => {
    try {
      setRows(await apiGet<PermissionRow[]>(`/incidents/${incidentId}/permissions`))
      setError(null)
    } catch (e) {
      // 404: no permission requests endpoint on this server (older backend); nothing to show
      setError(e instanceof ApiError && e.status === 404 ? null : errorMessage(e))
    }
  }, [incidentId])

  useEffect(() => {
    load()
  }, [load, n])

  if (error) return <p className="muted">Could not load permission requests: {error}</p>
  if (!rows || rows.length === 0) return null
  const pending = rows.filter((r) => r.status === 'pending').length
  return (
    <section id="sec-permissions" className={`card section-anchor perm-card${pending ? ' perm-open' : ''}`} aria-labelledby="sec-permissions-h">
      <header>
        <h2 id="sec-permissions-h">
          <Icon name="shield" /> Permission {pending ? 'required' : 'requests'}
        </h2>
        <span className="badges">
          {pending > 0 && <Pill tone="warn">{pending} pending</Pill>}
          <Pill tone="none">{rows.length} total</Pill>
        </span>
      </header>
      <p className="muted perm-intro">
        TraceForge found a repair that needs access beyond the scope the evidence justifies on its own. Nothing outside the
        approved scope is changed. An approval covers only the file, key and content shown here; if the change differs, you
        are asked again. An approved patch still has to pass the reproducer, visible and hidden tests before it counts as verified.
      </p>
      {rows.map((r) => (
        <PermissionRequestCard key={r.request.id} incidentId={incidentId} row={r} onDecided={() => (load(), onChanged())} />
      ))}
    </section>
  )
}

function PermissionRequestCard({ incidentId, row, onDecided }: { incidentId: string; row: PermissionRow; onDecided: () => void }) {
  const { request: q, status } = row
  const [reviewer, setReviewer] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [readOnly, setReadOnly] = useState(false)
  const toast = useToast()
  const isDiff = q.intended_change.startsWith('---') || q.intended_change.startsWith('diff ')

  async function decide(decision: 'approve' | 'reject') {
    if (!reviewer.trim()) {
      setError('Reviewer name is required.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await apiPost(`/incidents/${incidentId}/permissions/${q.id}/decision`, {
        decision,
        request_sha256: row.request_sha256,
        reviewer: reviewer.trim(),
        note: note.trim(),
      })
      toast(decision === 'approve' ? 'Access approved for this request only' : 'Access rejected: the file is not modified', decision === 'approve' ? 'ok' : 'bad')
      onDecided()
    } catch (e) {
      if (isShowcase(e)) {
        setReadOnly(true)
        toast(SHOWCASE_NOTICE, 'warn')
      } else if (e instanceof ApiError && e.status === 409) {
        setError(`Conflict (409): ${e.message}. The list has been reloaded.`)
        onDecided()
      } else setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className={`perm-req perm-${status}`} aria-label={`Permission request for ${q.config_key ?? q.files.join(', ')}`}>
      <div className="perm-head">
        <div>
          <div className="perm-title">
            <Icon name={status === 'pending' ? 'alert' : status === 'approved' ? 'check-circle' : 'x'} />
            <strong>{q.action === 'write' ? 'Write access' : 'Read access'}</strong>
            <span className="muted">{q.kind === 'config_key' ? 'configuration key' : 'file outside the diagnosed target'}</span>
          </div>
          <div className="perm-targets">
            {q.config_key && <span className="tag mono">{q.config_key}</span>}
            {q.files.map((f) => (
              <span key={f} className="tag mono">
                {f}
              </span>
            ))}
          </div>
        </div>
        <Pill tone={TONE[status]}>{LABEL[status]}</Pill>
      </div>

      <div className="perm-grid">
        <div>
          <h3>Why access is needed</h3>
          <p className="prewrap">{q.reason || '—'}</p>
          <h3>Supporting evidence</h3>
          {q.evidence.length ? (
            <ul className="perm-ev">
              {q.evidence.map((e) => (
                <li key={e.id}>
                  <span className="mono">{e.id}</span> <span className="tag">{e.kind}</span> <span className="muted">{e.excerpt}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No evidence items cited.</p>
          )}
        </div>
        <div>
          <h3>Safety and affected code</h3>
          <ul className="perm-list">
            {q.safety.map((s) => (
              <li key={s}>{s}</li>
            ))}
            {q.dependencies.map((d) => (
              <li key={d}>
                Reads this setting: <span className="mono">{d}</span>
              </li>
            ))}
          </ul>
          <div className="hash-line">
            <span className="muted">request sha256</span> <span className="mono">{row.request_sha256.slice(0, 16)}…</span>
            <CopyButton text={row.request_sha256} />
          </div>
        </div>
      </div>

      <h3>{isDiff ? 'Proposed change' : 'Intended modification'}</h3>
      {isDiff ? <DiffView diff={q.intended_change} /> : <p className="prewrap perm-change">{q.intended_change}</p>}

      {status === 'pending' ? (
        <form className="perm-actions" onSubmit={(e) => e.preventDefault()} aria-label="Decide permission request">
          <label className="field">
            Reviewer name
            <input value={reviewer} maxLength={80} onChange={(e) => setReviewer(e.target.value)} autoComplete="name" aria-required="true" />
          </label>
          <label className="field">
            Note (optional)
            <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          </label>
          <div className="perm-buttons">
            <button type="button" className="btn btn-primary" disabled={busy || readOnly} onClick={() => decide('approve')}>
              <Icon name="check" /> Approve this access
            </button>
            <button type="button" className="btn btn-danger" disabled={busy || readOnly} onClick={() => decide('reject')}>
              <Icon name="x" /> Reject
            </button>
          </div>
          {readOnly && <p className="muted">{SHOWCASE_NOTICE}</p>}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </form>
      ) : (
        <p className="muted perm-outcome" role="status">
          {status === 'approved' && 'Approved: the repair continued within this scope and went through the normal sandbox verification.'}
          {status === 'rejected' && 'Rejected: the file was not modified, and the repair could not proceed without this authorization.'}
          {status === 'expired' && 'No decision arrived in time, so the request was treated as rejected and nothing was modified.'}
          {row.decision && ` Decided by ${row.decision.by.replace(/^reviewer:/, '')} on ${exactTime(row.decision.at)}.`}
          {row.decision?.note && ` Note: ${row.decision.note}`}
        </p>
      )}
    </article>
  )
}
