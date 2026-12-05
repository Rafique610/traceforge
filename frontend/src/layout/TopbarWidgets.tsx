import { useEffect, useRef, useState, type FormEvent } from 'react'
import { apiGet } from '../shared/api'
import { incidentHref } from '../shared/router'
import type { AuditEvent, IncidentPage } from '../shared/types'
import { Icon, Time } from '../shared/ui'

/** Global search: filters the investigations list by symptom, service or id. */
export function GlobalSearch() {
  const [q, setQ] = useState('')
  function submit(e: FormEvent) {
    e.preventDefault()
    window.location.hash = q.trim() ? `#/incidents?q=${encodeURIComponent(q.trim())}` : '#/incidents'
  }
  return (
    <form className="gsearch" role="search" onSubmit={submit}>
      <Icon name="search" size={15} />
      <input type="search" aria-label="Search investigations" placeholder="Search investigations…" value={q} onChange={(e) => setQ(e.target.value)} />
    </form>
  )
}

function useOutside(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const on = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && close()
    const key = (e: KeyboardEvent) => e.key === 'Escape' && close()
    document.addEventListener('mousedown', on)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('mousedown', on)
      document.removeEventListener('keydown', key)
    }
  }, [open, close])
  return ref
}

/** Notifications: the latest real audit events of the five most recent investigations, fetched on open. */
export function Notifications() {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState<AuditEvent[] | null>(null)
  const [failed, setFailed] = useState(false)
  const ref = useOutside(open, () => setOpen(false))

  async function toggle() {
    const next = !open
    setOpen(next)
    if (!next) return
    try {
      const page = await apiGet<IncidentPage>('/incidents?limit=5&offset=0')
      const lists = await Promise.all(page.items.map((i) => apiGet<AuditEvent[]>(`/incidents/${i.id}/events`).catch(() => [])))
      setItems(lists.flat().sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, 8))
      setFailed(false)
    } catch {
      setFailed(true)
    }
  }

  return (
    <div className="menu-wrap" ref={ref}>
      <button type="button" className="btn btn-ghost icon-btn" aria-label="Notifications" aria-expanded={open} aria-haspopup="true" onClick={toggle}>
        <Icon name="bell" />
      </button>
      {open && (
        <div className="menu menu-wide">
          <div className="menu-h">Recent activity</div>
          {failed ? (
            <p className="muted menu-pad">Could not load recent events.</p>
          ) : items === null ? (
            <p className="muted menu-pad">Loading…</p>
          ) : items.length === 0 ? (
            <p className="muted menu-pad">No recorded events yet.</p>
          ) : (
            <ul className="menu-list">
              {items.map((e) => (
                <li key={`${e.incident_id}-${e.id}`}>
                  <a href={incidentHref(e.incident_id)} onClick={() => setOpen(false)}>
                    <span className="mono">{e.incident_id.slice(0, 8)}</span> {e.to_state ? e.to_state.replace(/_/g, ' ').toLowerCase() : e.event_type.replace(/_/g, ' ')}
                    <span className="muted">
                      {' '}
                      · <Time iso={e.created_at} />
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

/** Profile menu. There is no authentication, so the user is always the local user. */
export function ProfileMenu() {
  const [open, setOpen] = useState(false)
  const ref = useOutside(open, () => setOpen(false))
  return (
    <div className="menu-wrap" ref={ref}>
      <button type="button" className="avatar" aria-label="Profile menu" aria-expanded={open} aria-haspopup="true" onClick={() => setOpen((v) => !v)}>
        LU
      </button>
      {open && (
        <div className="menu">
          <div className="menu-h">local user</div>
          <p className="muted menu-pad">No sign-in on this deployment. Reviews are recorded under the name you type.</p>
          <a className="menu-item" href="#/settings" onClick={() => setOpen(false)}>
            <Icon name="settings" size={14} /> Settings
          </a>
        </div>
      )}
    </div>
  )
}
