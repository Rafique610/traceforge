import { useCallback, useEffect, useRef, useState } from 'react'
import { useToast } from '../shared/toast'
import { ApiError, SHOWCASE_NOTICE, apiGet, apiPost, errorMessage, isShowcase } from '../shared/api'
import type { Guidance, GuidanceCreate, GuidanceKind } from '../shared/types'
import { Icon, Time } from '../shared/ui'

const KINDS: { kind: GuidanceKind; label: string; examples: string[] }[] = [
  { kind: 'hint', label: 'Hint', examples: ['The failure started after the last config change.', 'Check how the timeout is read from settings.'] },
  { kind: 'constraint', label: 'Constraint', examples: ['Do not modify this module.', 'Keep the public function signature unchanged.'] },
  { kind: 'question', label: 'Question', examples: ['Explain why this patch is necessary.', 'Which evidence rules out a runtime dependency?'] },
  { kind: 'evidence', label: 'Additional evidence', examples: ['Log excerpt: ', 'The error only appears under concurrent requests.'] },
  { kind: 'change_request', label: 'Change request', examples: ['Fix the root cause instead of catching the exception.', 'Add a guard for the empty-list case.'] },
]
const LABEL: Record<string, string> = Object.fromEntries(KINDS.map((k) => [k.kind, k.label]))

interface Props {
  incidentId: string
  /** True only in states where the backend accepts POST /investigate. */
  canReinvestigate: boolean
  reinvestigateHint: string
  investigating: boolean
  onReinvestigate: () => void
  /** Set by the engineer controls (Request Hint, Give Feedback, Add Instruction): selects a kind and focuses the box. */
  preset?: { kind: GuidanceKind; n: number } | null
}

/** Guidance composer + history. Guidance is engineer evidence for the NEXT investigation; it changes nothing by itself. */
export function GuidancePanel({ incidentId, canReinvestigate, reinvestigateHint, investigating, onReinvestigate, preset }: Props) {
  const toast = useToast()
  const box = useRef<HTMLTextAreaElement>(null)
  const [appliedPreset, setAppliedPreset] = useState(0)
  const [items, setItems] = useState<Guidance[] | null>(null)
  const [loadNote, setLoadNote] = useState<string | null>(null)
  const [kind, setKind] = useState<GuidanceKind>('hint')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [readOnly, setReadOnly] = useState(false)

  const load = useCallback(async () => {
    try {
      setItems(await apiGet<Guidance[]>(`/incidents/${incidentId}/guidance`))
      setLoadNote(null)
    } catch (e) {
      setItems([])
      setLoadNote(
        e instanceof ApiError && e.status === 404
          ? 'This server does not offer guidance yet.'
          : `Could not load previous guidance: ${errorMessage(e)}`,
      )
    }
  }, [incidentId])

  useEffect(() => {
    load()
  }, [load])

  // Adjust state while rendering when a new preset arrives (no effect needed), then focus the box.
  if (preset && preset.n !== appliedPreset) {
    setAppliedPreset(preset.n)
    setKind(preset.kind)
  }
  useEffect(() => {
    if (appliedPreset) box.current?.focus()
  }, [appliedPreset])

  async function submit() {
    const body: GuidanceCreate = { kind, text: text.trim() }
    if (!body.text) {
      setError('Write the guidance first.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const g = await apiPost<Guidance>(`/incidents/${incidentId}/guidance`, body)
      setItems((prev) => [...(prev ?? []), g])
      setText('')
      toast(`${LABEL[g.kind] ?? 'Guidance'} added: used on the next investigation`)
    } catch (e) {
      if (isShowcase(e)) {
        setReadOnly(true)
        toast(SHOWCASE_NOTICE, 'warn')
      } else setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const current = KINDS.find((k) => k.kind === kind)!
  const pending = (items ?? []).filter((g) => !g.consumed).length

  return (
    <div className="guidance">
      <div className="seg seg-wrap" role="radiogroup" aria-label="Guidance kind">
        {KINDS.map((k) => (
          <button key={k.kind} type="button" role="radio" aria-checked={kind === k.kind} onClick={() => setKind(k.kind)}>
            {k.label}
          </button>
        ))}
      </div>
      <label className="field" style={{ marginTop: 12 }}>
        Guidance for the agent
        <textarea
          ref={box}
          rows={3}
          maxLength={4000}
          value={text}
          placeholder={current.examples[0]}
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <div className="quick" aria-label="Quick insert examples">
        {current.examples.map((ex) => (
          <button key={ex} type="button" className="chip" onClick={() => setText((t) => (t.trim() ? `${t.trim()} ${ex}` : ex))}>
            {ex.trim()}
          </button>
        ))}
      </div>
      {readOnly && (
        <div className="notice warn-box" role="note">
          {SHOWCASE_NOTICE}
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="row-actions">
        <button type="button" className="btn btn-sm" disabled={busy} onClick={submit}>
          <Icon name="send" size={14} />
          {busy ? 'Adding…' : `Add ${current.label.toLowerCase()}`}
        </button>
        <button
          type="button"
          className="btn btn-sm btn-primary"
          disabled={!canReinvestigate || investigating}
          title={canReinvestigate ? undefined : reinvestigateHint}
          onClick={onReinvestigate}
        >
          <Icon name="refresh" size={14} />
          Re-investigate with guidance
        </button>
      </div>
      {!canReinvestigate && <p className="hint-text">{reinvestigateHint}</p>}

      <h3 className="mini-h">
        Previous guidance {items && items.length > 0 && <span className="muted">({items.length}, {pending} not yet used)</span>}
      </h3>
      {items === null ? (
        <p className="muted">Loading guidance…</p>
      ) : loadNote ? (
        <p className="muted">{loadNote}</p>
      ) : items.length === 0 ? (
        <p className="muted">No guidance yet. It is passed to the agent as labelled engineer evidence on the next investigation.</p>
      ) : (
        <ol className="g-list" aria-label="Previous guidance">
          {[...items].reverse().map((g) => (
            <li key={g.id}>
              <div className="g-head">
                <span className={`tag g-${g.kind}`}>{LABEL[g.kind] ?? g.kind}</span>
                <span className={`tag ${g.consumed ? 'tag-ok' : ''}`}>{g.consumed ? 'used by agent' : 'not yet used'}</span>
                <span className="muted">
                  <Time iso={g.created_at} />
                </span>
              </div>
              <p className="prewrap">{g.text}</p>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
