import { useCallback, useEffect, useState } from 'react'
import { ApiError, SHOWCASE_NOTICE, apiDelete, apiGet, errorMessage, isShowcase } from '../shared/api'
import { Icon, Pill } from '../shared/ui'

/** GET /incidents/{id}/execution (backend: executions.py). */
export interface ExecutionInfo {
  incident_id: string
  kind: 'saved_run' | 'investigation' | 'reinvestigation'
  origin_incident_id: string | null
  reinvestigations: { incident_id: string; state: string; created_at: string }[]
  running: boolean
  workspace: { exists: boolean; label: string; cleaned: boolean; files: number; note: string }
  protected: string[]
  can_reinvestigate: boolean
}
interface Listing {
  path: string
  type: 'dir' | 'file'
  items?: { name: string; type: 'dir' | 'file'; size: number | null }[]
  content?: string
}

const KIND: Record<ExecutionInfo['kind'], { label: string; tone: 'info' | 'accent' | 'none'; text: string }> = {
  saved_run: { label: 'Saved run', tone: 'info', text: 'Recorded earlier. Everything on this page was read from that record; nothing here was generated now.' },
  investigation: { label: 'Original investigation', tone: 'none', text: 'Everything on this page is what this investigation recorded. Browsing it never calls the model.' },
  reinvestigation: { label: 'Reinvestigation (new execution)', tone: 'accent', text: 'A new investigation of the same lab case, run in its own disposable working copy. Its results are new and separate from the original.' },
}

function Browser({ id }: { id: string }) {
  const [path, setPath] = useState('')
  const [view, setView] = useState<Listing | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let live = true
    setErr(null)
    apiGet<Listing>(`/incidents/${id}/execution/files?path=${encodeURIComponent(path)}`)
      .then((v) => live && setView(v))
      .catch((e) => live && setErr(errorMessage(e)))
    return () => {
      live = false
    }
  }, [id, path])
  const up = path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : ''
  const join = (n: string) => (path ? `${path}/${n}` : n)
  return (
    <div className="exec-files">
      <div className="exec-path mono">
        working copy / {path || '(root)'}
        {path && (
          <button type="button" className="btn btn-sm btn-ghost" onClick={() => setPath(view?.type === 'file' ? up : up)}>
            Up
          </button>
        )}
      </div>
      {err && <p className="error" role="alert">{err}</p>}
      {view?.type === 'dir' && (
        <ul className="exec-list">
          {(view.items ?? []).map((i) => (
            <li key={i.name}>
              <button type="button" className="hx-link-btn" onClick={() => setPath(join(i.name))}>
                <Icon name={i.type === 'dir' ? 'chevron-right' : 'file'} size={12} /> {i.name}
              </button>
              {i.size != null && <span className="muted"> {i.size} B</span>}
            </li>
          ))}
          {(view.items ?? []).length === 0 && <li className="muted">Empty directory.</li>}
        </ul>
      )}
      {view?.type === 'file' && <pre className="exec-file" tabIndex={0} aria-label={`Contents of ${view.path}`}>{view.content}</pre>}
    </div>
  )
}

/**
 * What kind of run this is, where it came from and, for a reinvestigation, its disposable working copy.
 * Reading this panel never calls the model; the only buttons that change anything are labelled.
 */
export function ExecutionPanel({ id, onChanged }: { id: string; onChanged?: () => void }) {
  const [info, setInfo] = useState<ExecutionInfo | null>(null)
  const [missing, setMissing] = useState(false)
  const [browse, setBrowse] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setInfo(await apiGet<ExecutionInfo>(`/incidents/${id}/execution`))
      setMissing(false)
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setMissing(true)
      else setMsg(errorMessage(e))
    }
  }, [id])
  useEffect(() => {
    load()
  }, [load])

  if (missing) return <p className="muted pad">Execution details are not available on this server.</p>
  if (!info) return <p className="muted pad">{msg ?? 'Loading…'}</p>
  const k = KIND[info.kind]
  const ws = info.workspace
  const reinv = info.kind === 'reinvestigation'

  async function remove() {
    setBusy(true)
    setMsg(null)
    try {
      await apiDelete(`/incidents/${id}/execution`)
      setConfirm(false)
      setBrowse(false)
      setMsg('The working copy was deleted. The incident, its audit trail and the dataset are unchanged.')
      await load()
      onChanged?.()
    } catch (e) {
      setMsg(isShowcase(e) ? SHOWCASE_NOTICE : errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="exec-panel">
      <div className="hx-badges">
        <Pill tone={k.tone}>{k.label}</Pill>
        {info.running && <Pill tone="warn">running</Pill>}
      </div>
      <p className="muted">{k.text}</p>
      {info.origin_incident_id && (
        <p>
          Started from <a href={`#/incidents/${info.origin_incident_id}`}>investigation {info.origin_incident_id.slice(0, 8)}</a>, which is unchanged.
        </p>
      )}
      {info.reinvestigations.length > 0 && (
        <div className="hx-ref">
          <h4>Reinvestigations of this incident ({info.reinvestigations.length})</h4>
          <ul>
            {info.reinvestigations.map((r) => (
              <li key={r.incident_id}>
                <a href={`#/incidents/${r.incident_id}`}>{r.incident_id.slice(0, 8)}</a> <span className="muted">{r.state} · {new Date(r.created_at).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {reinv && (
        <div className="hx-ref">
          <h4>Working copy (this execution only)</h4>
          {ws.exists ? (
            <>
              <p>
                <span className="mono">{ws.label}</span>, {ws.files} files. {ws.note} Files inside belong to this execution; the original's files are not here.
              </p>
              <div className="hx-actions">
                <button type="button" className="btn btn-sm" aria-expanded={browse} onClick={() => setBrowse((b) => !b)}>
                  {browse ? 'Hide files' : 'Browse files'}
                </button>
                {!confirm && (
                  <button type="button" className="btn btn-sm btn-danger" disabled={info.running} title={info.running ? 'Wait for the run to finish' : undefined} onClick={() => setConfirm(true)}>
                    Delete working copy
                  </button>
                )}
              </div>
              {confirm && (
                <div className="notice warn-box" role="alertdialog" aria-label="Confirm deleting the working copy">
                  Delete the working copy <span className="mono">{ws.label}</span>? Only this execution's disposable copy is removed. The incident, its audit trail, the dataset, the lab sources and earlier investigations are not touched. This cannot be undone.
                  <div className="hx-actions">
                    <button type="button" className="btn btn-sm btn-danger solid" disabled={busy} onClick={remove}>
                      {busy ? 'Deleting…' : 'Delete working copy'}
                    </button>
                    <button type="button" className="btn btn-sm" onClick={() => setConfirm(false)}>Cancel</button>
                  </div>
                </div>
              )}
              {browse && <Browser id={id} />}
            </>
          ) : (
            <p className="muted">{ws.cleaned ? 'The working copy was deleted.' : 'No working copy exists (the run has not created one yet).'}</p>
          )}
        </div>
      )}
      <details className="hx-ref">
        <summary>Protected, never modified by any run</summary>
        <ul>
          {info.protected.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </details>
      {msg && <p role="status" className="muted">{msg}</p>}
    </div>
  )
}
