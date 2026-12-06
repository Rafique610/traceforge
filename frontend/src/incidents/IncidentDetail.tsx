import { useCallback, useEffect, useRef, useState } from 'react'
import { GuidancePanel } from '../review/GuidancePanel'
import { PermissionPanel } from '../review/PermissionPanel'
import { ReviewPanel } from '../review/ReviewPanel'
import { useApi } from '../insights/data'
import { ExecutionPanel } from './ExecutionPanel'
import { ApiError, BASE, SHOWCASE_NOTICE, apiGet, apiPost, errorMessage, isShowcase } from '../shared/api'
import { DiffView } from '../shared/DiffView'
import { exactTime, shortId } from '../shared/format'
import { StateBadge } from '../shared/StateBadge'
import type { AuditEvent, EvidenceItem, GuidanceKind, Incident, Report, ReviewDecision } from '../shared/types'
import { useToast } from '../shared/toast'
import { CopyButton, Empty, ErrorBox, Icon, PageHeader, Pill, Skeleton, Time } from '../shared/ui'
import { AuditTimeline } from './AuditTimeline'
import { HitPath } from './HitPath'
import { clock } from './parts'
import { RUNNING_STATES } from './pipeline'
import { runCounts } from './facts'
import { ProvenanceTag } from './provenance'
import { StageTracker } from './StageTracker'
import { EvidenceSources } from './EvidenceSources'
import { ReadyCard } from './ReadyCard'
import { ContextColumn } from './ContextColumn'
import { IncidentColumn } from './IncidentColumn'
import { workspaceView } from './view'
import { EvidenceIds, Section, groupByKind, outcomeTone, testLabel } from './parts'

export { EvidenceIds }

/** States that still have work ahead of them, so the page polls state + audit events. */
const POLLING_STATES = RUNNING_STATES
export const POLL_MS = 2000
/** Upper bound on investigate polling (about 5 minutes) so a stuck run cannot poll forever. */
const MAX_INVESTIGATE_POLLS = 150

const NOT_INVESTIGABLE =
  'Only lab bugs can be investigated for now: the sandbox needs the bug’s code and tests. Start one from New incident › Lab bug.'

function investigateErrorText(e: unknown): string {
  if (isShowcase(e)) return SHOWCASE_NOTICE
  if (e instanceof ApiError) {
    if (e.status === 409) return 'This incident is already being investigated, or its current state does not allow a new investigation.'
    if (e.status === 503) return `No model provider is configured, so the investigation could not start. ${e.message}`.trim()
    if (e.status === 404) return 'This incident no longer exists.'
    return `The investigation could not be started (error ${e.status}): ${e.message}`
  }
  return 'Could not reach the server to start the investigation. Check your connection and try again.'
}

interface Data {
  report: Report
  evidence: EvidenceItem[]
  /** null when the audit trail could not be loaded; the stepper then falls back to state + report. */
  events: AuditEvent[] | null
}

export function IncidentDetail({ id }: { id: string }) {
  const [incident, setIncident] = useState<Incident | null>(null)
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const stateRef = useRef<string | null>(null)
  const [investigating, setInvestigating] = useState(false)
  const [investigateError, setInvestigateError] = useState<string | null>(null)
  const [investigateNote, setInvestigateNote] = useState<string | null>(null)
  const [confirmRe, setConfirmRe] = useState(false)
  const showcase = !!useApi<{ showcase: boolean }>('/insights/system').data?.showcase
  const [reBusy, setReBusy] = useState(false)
  const startState = useRef<string | null>(null)
  const statusRef = useRef<HTMLDivElement>(null)
  const [now, setNow] = useState(() => Date.now())
  const [tab, setTab] = useState<'patch' | 'context' | 'evidence'>('patch')
  const [preset, setPreset] = useState<{ kind: GuidanceKind; n: number } | null>(null)
  const [decide, setDecide] = useState<{ decision: ReviewDecision; n: number } | null>(null)
  const toast = useToast()

  useEffect(() => {
    const on = () => setTab('evidence')
    window.addEventListener('tf-show-evidence', on)
    return () => window.removeEventListener('tf-show-evidence', on)
  }, [])

  function review(decision: ReviewDecision) {
    setDecide((d) => ({ decision, n: (d?.n ?? 0) + 1 }))
    document.getElementById('sec-review')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }

  function ask(kind: GuidanceKind) {
    setPreset((p) => ({ kind, n: (p?.n ?? 0) + 1 }))
    document.getElementById('sec-guidance')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }

  async function investigate() {
    setInvestigateError(null)
    setInvestigateNote(null)
    startState.current = stateRef.current
    setInvestigating(true)
    try {
      await apiPost(`/incidents/${id}/investigate`, {})
    } catch (e) {
      setInvestigating(false)
      setInvestigateError(investigateErrorText(e))
      return
    }
    setInvestigateNote('Investigation started. This page refreshes until the incident state changes.')
    toast('Investigation started', 'info')
  }

  /** POST /reinvestigate: a NEW incident on a fresh disposable copy; this one is never modified. */
  async function reinvestigate() {
    setReBusy(true)
    setInvestigateError(null)
    try {
      const r = await apiPost<{ incident_id: string }>(`/incidents/${id}/reinvestigate`, {})
      toast('Reinvestigation started as a new incident', 'info')
      window.location.hash = `#/incidents/${r.incident_id}`
    } catch (e) {
      setInvestigateError(investigateErrorText(e))
    } finally {
      setReBusy(false)
      setConfirmRe(false)
    }
  }

  const load = useCallback(async () => {
    try {
      const [inc, report, evidence, events] = await Promise.all([
        apiGet<Incident>(`/incidents/${id}`),
        apiGet<Report>(`/incidents/${id}/report`),
        apiGet<EvidenceItem[]>(`/incidents/${id}/evidence`),
        apiGet<AuditEvent[]>(`/incidents/${id}/events`).catch(() => null),
      ])
      stateRef.current = inc.state
      setIncident(inc)
      setData({ report, evidence, events })
      setError(null)
    } catch (e) {
      setError(errorMessage(e))
    }
  }, [id])

  useEffect(() => {
    load()
  }, [load])

  // While the backend is working: poll state and the ordered audit events every 2 s; reload all when the state moves.
  const state = incident?.state
  useEffect(() => {
    if (!state || !POLLING_STATES.has(state)) return
    const t = setInterval(async () => {
      try {
        const [inc, events] = await Promise.all([
          apiGet<Incident>(`/incidents/${id}`),
          apiGet<AuditEvent[]>(`/incidents/${id}/events`).catch(() => null),
        ])
        if (inc.state !== stateRef.current) await load()
        else if (events) setData((d) => (d ? { ...d, events } : d))
      } catch {
        /* transient; next tick retries */
      }
    }, POLL_MS)
    return () => clearInterval(t)
  }, [id, state, load])

  // After POST /investigate: poll the incident (bounded, stops on unmount) until its state moves.
  useEffect(() => {
    if (!investigating) return
    let polls = 0
    let stopped = false
    const t = setInterval(async () => {
      polls += 1
      try {
        const inc = await apiGet<Incident>(`/incidents/${id}`)
        if (stopped) return
        if (inc.state !== startState.current) {
          clearInterval(t)
          await load()
          if (stopped) return
          setInvestigating(false)
          setInvestigateNote(`Investigation update: the incident is now ${inc.state}.`)
          statusRef.current?.focus()
          return
        }
      } catch {
        /* transient; next tick retries */
      }
      if (polls >= MAX_INVESTIGATE_POLLS && !stopped) {
        clearInterval(t)
        setInvestigating(false)
        setInvestigateNote(null)
        setInvestigateError('The investigation is taking longer than expected. Reload the page to check its current state.')
      }
    }, POLL_MS)
    return () => {
      stopped = true
      clearInterval(t)
    }
  }, [investigating, id, load])

  // Elapsed clock ticks only while work is in progress.
  const running = investigating || (!!state && POLLING_STATES.has(state))
  useEffect(() => {
    if (!running) return
    const t = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(t)
  }, [running])

  if (error && !data) {
    return (
      <>
        <PageHeader title="Investigation" />
        <ErrorBox onRetry={load} extra={<a href="#/incidents">Back to investigations</a>}>
          Could not load incident: {error}
        </ErrorBox>
      </>
    )
  }
  if (!incident || !data) {
    return (
      <div aria-busy="true">
        <span className="sr-only">Loading incident…</span>
        <PageHeader title="Investigation" />
        <div className="card pad">
          <Skeleton lines={3} block />
        </div>
        <div className="ws-grid">
          <div className="card pad">
            <Skeleton lines={8} />
          </div>
          <div className="card pad">
            <Skeleton lines={6} />
          </div>
        </div>
      </div>
    )
  }

  const v = workspaceView(incident, data)
  const { report, evidence, events, rc, patch, polling, stages, workflow, rationale, abstainReason, hits, files, verified, unverified, failed, lastRun, testsFailed, rb, tb, runs, confirmedPass, contextHits } = v

  // Elapsed: first recorded event (or creation) to now while running, else to the last recorded event.
  const times = (events ?? []).map((e) => new Date(e.created_at).getTime()).filter((t) => !Number.isNaN(t))
  const t0 = times.length ? Math.min(...times) : new Date(incident.created_at).getTime()
  const t1 = running ? now : times.length ? Math.max(...times) : new Date(incident.updated_at).getTime()

  const canReinvestigate = incident.state === 'CREATED' && !!incident.case_id && !polling
  const reinvestigateHint = !incident.case_id
    ? 'Only lab bugs can be re-investigated: the sandbox needs the bug’s code and tests.'
    : `Guidance is used by the next run of this same incident, and the backend starts an investigation only from CREATED; this incident is ${incident.state}. “Reinvestigate…” in the header starts a new incident in a fresh copy; guidance added here is not carried over to it.`

  const current =
    workflow.find((s) => s.status === 'active' || s.status === 'fail') ?? [...workflow].reverse().find((s) => s.status !== 'idle')
  const reviewOpen = incident.state === 'REVIEW_PENDING' && !report.review
  const added = files.reduce((a, f) => a + f.add, 0)
  const removed = files.reduce((a, f) => a + f.del, 0)

  return (
    <article className="workspace">
      <PageHeader
        title={`Investigation #${shortId(incident.id)}`}
        badge={<StateBadge state={incident.state} />}
        sub={
          <>
            {current ? `${current.title}: ${current.label}` : 'No stage reported yet'} · {report.header.service ?? 'No service'}
            {report.header.case_id ? ` · ${report.header.case_id}` : ''} · created <Time iso={report.header.created_at} />
            {polling && <span className="live-dot"> live, refreshing every 2 s</span>}
          </>
        }
        actions={
          <>
            <span className="elapsed big-clock" title="From the first recorded event to the latest (or now, while running)">
              <Icon name="clock" size={16} /> Elapsed: {clock(t1 - t0)}
            </span>
            <button type="button" className="btn btn-soft" onClick={() => document.getElementById('sec-audit')?.scrollIntoView?.({ behavior: 'smooth' })}>
              View Logs <Icon name="chevron-right" size={14} />
            </button>
            <a className="btn" href={`${BASE}/incidents/${id}/report?format=md`} target="_blank" rel="noreferrer">
              Report (Markdown)
            </a>
            <a className="btn" href={`#/hierarchy?incident=${id}`} title="Draw what this investigation retrieved, diagnosed and patched on the layered repository hierarchy (saved data only)">
              <Icon name="layers" size={14} /> Open in hierarchy
            </a>
            {incident.state === 'CREATED' ? (
              <button
                type="button"
                className="btn btn-primary"
                disabled={investigating || polling || !incident.case_id || showcase}
                title={showcase ? SHOWCASE_NOTICE : incident.case_id ? undefined : NOT_INVESTIGABLE}
                aria-busy={investigating}
                onClick={investigate}
              >
                {investigating ? 'Investigating…' : 'Investigate'}
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary"
                disabled={investigating || polling || reBusy || !incident.case_id || showcase}
                title={showcase ? SHOWCASE_NOTICE : incident.case_id ? 'Run a new investigation of this case in a fresh disposable copy. This incident stays unchanged.' : NOT_INVESTIGABLE}
                aria-expanded={confirmRe}
                onClick={() => setConfirmRe(true)}
              >
                <Icon name="refresh" size={14} /> Reinvestigate…
              </button>
            )}
          </>
        }
      />
      <section className="card tracker-card" aria-labelledby="wf-h">
        <h2 id="wf-h" className="sr-only">
          Workflow
        </h2>
        <StageTracker stages={workflow} />
        {!events && <p className="steps-hint">Audit trail unavailable; stages derived from state and report.</p>}
      </section>
      {error && <ErrorBox>Refresh failed: {error}</ErrorBox>}
      <div ref={statusRef} tabIndex={-1} role="status" aria-live="polite" className="muted status-line">
        {investigateNote}
      </div>
      {confirmRe && (
        <div className="notice warn-box" role="alertdialog" aria-label="Confirm reinvestigation">
          <strong>Reinvestigate this case?</strong> This starts a <em>new</em> investigation (a new incident) in its own disposable working copy and calls the configured model provider, which uses API budget. This incident, its saved results and the dataset are not changed.
          <div className="hx-actions">
            <button type="button" className="btn btn-sm btn-primary" disabled={reBusy} onClick={reinvestigate}>
              {reBusy ? 'Starting…' : 'Start reinvestigation'}
            </button>
            <button type="button" className="btn btn-sm" onClick={() => setConfirmRe(false)}>Cancel</button>
          </div>
        </div>
      )}
      {!incident.case_id && incident.state === 'CREATED' && <p className="muted">{NOT_INVESTIGABLE}</p>}
      {investigateError && (
        <p role="alert" className="error">
          {investigateError}
        </p>
      )}

      <div className="ws3">
        {/* ---------------- LEFT: incident + live activity ---------------- */}
        <IncidentColumn v={v} polling={polling} />
        {/* ---------------- CENTRE: stages, patch, validation, controls ---------------- */}
        <div className="ws-centre">
          <PermissionPanel incidentId={id} events={events} onChanged={load} />
          <Section
            id="sec-patch"
            title="Proposed patch"
            className="patch-card"
            aside={
              patch && (
                <span className="badges">
                  <span className="delta">
                    <span className="plus">+{added}</span> / <span className="minus">-{removed}</span>
                  </span>
                  <CopyButton text={patch.diff} label="Copy diff" />
                </span>
              )
            }
          >
            <div className="tabs" role="tablist" aria-label="Patch views">
              {(
                [
                  ['patch', 'Proposed Patch'],
                  ['context', 'File Context'],
                  ['evidence', `Evidence (${evidence.length})`],
                ] as const
              ).map(([k, l]) => (
                <button key={k} type="button" role="tab" id={`tab-${k}`} aria-selected={tab === k} aria-controls={`panel-${k}`} onClick={() => setTab(k)}>
                  {l}
                </button>
              ))}
            </div>

            <div role="tabpanel" id="panel-patch" aria-labelledby="tab-patch" hidden={tab !== 'patch'}>
              {patch ? (
                <>
                  <div className="pad hash-pad">
                    <div className="hash-line">
                      <span className="muted">patch sha256</span> <span className="mono">{patch.sha256}</span>
                      <CopyButton text={patch.sha256} />
                      {patch.signature_changed && <span className="tag tag-warn">signature changed</span>}
                    </div>
                  </div>
                  {files.length === 0 && (
                    <ul className="filelist" aria-label="Affected files">
                      {patch.paths.map((p) => (
                        <li key={p}>
                          <span className="path">{p}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <DiffView diff={patch.diff} />
                  <div className="why">
                    <Icon name="check-circle" size={20} />
                    <div>
                      <div className="why-h">
                        Why this fix? <span className="tag">model explanation</span>
                      </div>
                      <p className="prewrap">{rationale ?? 'The diagnosis recorded no rationale.'}</p>
                    </div>
                  </div>
                  {patch.impact.length > 0 && (
                    <details className="fold">
                      <summary>Impact ({patch.impact.length})</summary>
                      <pre>{JSON.stringify(patch.impact, null, 2)}</pre>
                    </details>
                  )}
                </>
              ) : rc.status === 'RUNTIME_DEPENDENCY' ? (
                <div className="pad">
                  <div className="outcome" data-outcome="runtime_dependency">
                    <p>
                      <strong>No patch:</strong> runtime dependency <code>{report.outcome.dependency ?? 'unknown'}</code> is failing.
                    </p>
                    <p>
                      Evidence: <EvidenceIds ids={report.outcome.dependency_evidence_ids} />
                    </p>
                  </div>
                </div>
              ) : rc.status === 'INCONCLUSIVE' ? (
                <div className="pad">
                  <div className="outcome" data-outcome="insufficient_evidence">
                    <p>
                      <strong>Inconclusive:</strong> missing evidence.
                    </p>
                    {report.outcome.missing_evidence.length === 0 ? (
                      <p className="muted">The report lists no specific missing items.</p>
                    ) : (
                      <ul>
                        {report.outcome.missing_evidence.map((m, i) => (
                          <li key={i}>{m}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              ) : (
                <Empty title="No patch proposed." compact>
                  {stages[3].detail ? <p>Patch generation ended without a patch: {stages[3].detail}.</p> : null}
                </Empty>
              )}
            </div>

            <div role="tabpanel" id="panel-context" aria-labelledby="tab-context" hidden={tab !== 'context'}>
              <p className="ev-note">
                File contents are not served by the API. These are the retrieved code regions and evidence locations for the
                patched files.
              </p>
              {contextHits.length > 0 ? (
                <HitPath hits={contextHits} snapshot={report.header.base_sha} />
              ) : (
                <Empty title="No retrieved regions in the patched files" compact />
              )}
            </div>

            <div role="tabpanel" id="panel-evidence" aria-labelledby="tab-evidence" hidden={tab !== 'evidence'}>
              <p className="ev-note">
                Secrets and environment values are redacted before storage. Each item&apos;s SHA-256 is its fingerprint; the label
                says whether it was observed at runtime or declared in a file.
              </p>
              {evidence.length === 0 ? (
                <Empty title="No evidence collected yet." compact />
              ) : (
                groupByKind(evidence).map(([kind, items]) => (
                  <details className="ev-group" key={kind} open={items.length <= 6}>
                    <summary className="ev-sum">
                      {kind} <span className="tag">{items.length}</span>
                    </summary>
                    <ol className="evidence">
                      {items.map((e) => (
                        <li key={e.id} id={`ev-${e.id}`}>
                          <div className="row">
                            <span className="mono ev-id">{e.id}</span>
                            <ProvenanceTag item={e} />
                            <span className="muted">
                              {e.service}
                              {e.path ? ` · ${e.path}${e.line != null ? `:${e.line}` : ''}` : ''}
                              {e.ts ? ` · ${exactTime(e.ts)}` : ''}
                            </span>
                            <span className="mono muted" title={e.sha256}>
                              sha {e.sha256.slice(0, 8)}
                            </span>
                          </div>
                          <details>
                            <summary>{e.content.slice(0, 160) || '(empty)'}</summary>
                            <pre>{e.content}</pre>
                          </details>
                        </li>
                      ))}
                    </ol>
                  </details>
                ))
              )}
            </div>
          </Section>

          <section className="card action-bar" aria-label="Engineer actions">
            <button type="button" className="btn btn-primary" disabled={!reviewOpen} onClick={() => review('approve')}>
              <Icon name="check" size={15} /> Approve Fix
            </button>
            <button type="button" className="btn btn-danger" disabled={!reviewOpen} onClick={() => review('reject')}>
              <Icon name="x" size={15} /> Reject Fix
            </button>
            <button type="button" className="btn" disabled={!reviewOpen} onClick={() => review('changes_requested')}>
              <Icon name="refresh" size={15} /> Request Changes
            </button>
            <button type="button" className="btn" onClick={() => ask('question')}>
              <Icon name="message" size={15} /> Request Hint
            </button>
            <button type="button" className="btn" onClick={() => ask('change_request')}>
              <Icon name="send" size={15} /> Give Feedback
            </button>
            <button type="button" className="btn" onClick={() => ask('constraint')}>
              <Icon name="plus" size={15} /> Add Instruction
            </button>
            {!reviewOpen && (
              <p className="small muted ab-note">
                {report.review ? 'A review decision is already recorded.' : `Review opens at REVIEW_PENDING (now ${incident.state}).`} Guidance can be added at any time.
              </p>
            )}
          </section>
        </div>

        {/* ---------------- RIGHT: diagnosis + repository context ---------------- */}
        <ContextColumn v={v} incident={incident} />
      </div>

      <div className="ws-bottom">
        <EvidenceSources v={v} />
        <ReadyCard v={v} state={incident.state} />
      </div>

      <div className="ws-more">
        <div className="ws-more-col">
          {(failed || testsFailed) && (
            <Section id="sec-problem" title="Investigation problem" className="problem-card">
              <dl className="problem">
                <dt>Problem</dt>
                <dd>{report.symptom ?? 'No symptom recorded.'}</dd>
                <dt>Error</dt>
                <dd>
                  {failed ? (
                    <>
                      <code>{String(failed.payload.error ?? 'error')}</code> <span className="prewrap">{String(failed.payload.message ?? '')}</span>
                    </>
                  ) : lastRun ? (
                    `Sandbox validation failed: ${lastRun.failed} of ${lastRun.passed + lastRun.failed} tests failed in suite ${lastRun.suite} (attempt ${lastRun.attempt}).`
                  ) : (
                    'The incident is UNVERIFIED: the patch did not pass sandbox validation.'
                  )}
                </dd>
                <dt>What was attempted</dt>
                <dd>{workflow.filter((s) => s.status === 'done' || s.status === 'warn').map((s) => s.title).join(' → ') || 'Nothing completed.'}</dd>
                <dt>Evidence found</dt>
                <dd>
                  {evidence.length} item{evidence.length === 1 ? '' : 's'}
                  {hits != null ? `, ${hits} retrieval hits` : ''}
                </dd>
                <dt>Why</dt>
                <dd>
                  {abstainReason ? <code>{abstainReason}</code> : failed ? 'The run stopped on the error above.' : 'The proposed change did not make the failing tests pass.'}
                </dd>
                <dt>Suggested next action</dt>
                <dd>
                  {failed
                    ? 'Check the error, add missing context as guidance, then re-investigate when the backend allows it.'
                    : 'Read the failing tests, then reject or request changes with a constraint so the next run avoids the same patch.'}
                </dd>
              </dl>
            </Section>
          )}

          <Section id="sec-sandbox" title="Validation" aside={<Pill tone={tb.tone}>{tb.label}</Pill>}>
            {runs.length === 0 ? (
              <Empty title="No validation runs yet." compact>
                Results appear only after the sandbox reports them.
              </Empty>
            ) : (
              <div className="runs">
                {runs.map((r) => {
                  const c = runCounts(r)
                  const ok = confirmedPass && r === lastRun
                  return (
                    <div key={`${r.attempt}-${r.suite}`} className="vrun">
                      <div className="vrun-head">
                        <span>
                          Attempt {r.attempt} · <span className="mono">{r.suite}</span>
                        </span>
                        <span className={`tag ${outcomeTone(r.outcome)}`}>{r.outcome}</span>
                      </div>
                      <div className="counts">
                        <div>
                          <b>{c.executed}</b>executed
                        </div>
                        <div className={ok ? 'c-ok' : ''}>
                          <b>{c.passed}</b>passed
                        </div>
                        <div className={c.failed > 0 ? 'c-bad' : ''}>
                          <b>{c.failed}</b>failed
                        </div>
                        <div>
                          <b>{c.skipped ?? '—'}</b>skipped
                        </div>
                      </div>
                      {c.files.length > 0 && (
                        <p className="small muted">
                          Test files: {c.files.map((f) => <code key={f}>{f}</code>)}
                        </p>
                      )}
                      {r.tests.length > 0 && (
                        <ul className="tests">
                          {r.tests.map((t, i) => {
                            const l = testLabel(t)
                            return (
                              <li key={i}>
                                <code>{l.name}</code>
                                {l.outcome && <span className={`tag ${outcomeTone(l.outcome)}`}>{l.outcome}</span>}
                              </li>
                            )
                          })}
                        </ul>
                      )}
                      {c.errors.length > 0 && (
                        <details className="fold" open={c.failed > 0}>
                          <summary>Error output ({c.errors.length})</summary>
                          {c.errors.map((e, i) => (
                            <pre key={i}>
                              {e.name ? `${e.name}\n` : ''}
                              {e.text}
                            </pre>
                          ))}
                        </details>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </Section>

          <Section
            id="sec-review"
            title="Engineer review"
            aside={
              <span className="badges">
                <Pill tone={rb.tone}>{rb.label}</Pill>
                <Pill tone={tb.tone}>{tb.label}</Pill>
              </span>
            }
          >
            <ul className="summary-list" aria-label="Review summary">
              <li>
                <span className="q">What changed</span>
                <span>
                  {patch
                    ? `${patch.paths.length} file(s): ${patch.paths.join(', ')}${files.length ? ` (+${files.reduce((a, f) => a + f.add, 0)} −${files.reduce((a, f) => a + f.del, 0)})` : ''}`
                    : 'No patch was proposed.'}
                </span>
              </li>
              <li>
                <span className="q">Did sandbox verification pass</span>
                <span>
                  {verified || events?.some((e) => e.to_state === 'VERIFIED') ? 'Yes: the audit trail records VERIFIED.' : unverified ? 'No: the incident is UNVERIFIED.' : 'Not verified: this incident has no passing sandbox result.'}
                </span>
              </li>
            </ul>
            <div className="review-wrap">
              <ReviewPanel incidentId={id} state={incident.state} patchSha256={patch?.sha256 ?? null} review={report.review} onChanged={load} request={decide} />
            </div>
          </Section>

        </div>
        <div className="ws-more-col">
          <Section id="sec-guidance" title="Guidance">
            <GuidancePanel
              incidentId={id}
              canReinvestigate={canReinvestigate}
              reinvestigateHint={reinvestigateHint}
              investigating={investigating}
              onReinvestigate={investigate}
              preset={preset}
            />
          </Section>

          <Section id="sec-exec" title="Run & history">
            <ExecutionPanel id={id} onChanged={load} />
          </Section>

          <Section id="sec-audit" title={`Audit timeline (${events?.length ?? 0})`}>
            {events ? <AuditTimeline events={events} /> : <p className="muted pad">The audit trail could not be loaded.</p>}
          </Section>

        </div>
      </div>
    </article>
  )
}
