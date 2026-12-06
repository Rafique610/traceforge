import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { ContextColumn } from '../incidents/ContextColumn'
import { EvidenceSources } from '../incidents/EvidenceSources'
import { HitPath } from '../incidents/HitPath'
import { IncidentColumn } from '../incidents/IncidentColumn'
import { workspaceView, type WorkspaceView } from '../incidents/view'
import { useApi, type DemoCase, type SystemInfo } from '../insights/data'
import { ReviewPanel } from '../review/ReviewPanel'
import { apiGet, errorMessage } from '../shared/api'
import { DiffView } from '../shared/DiffView'
import { incidentHref } from '../shared/router'
import { StateBadge } from '../shared/StateBadge'
import type { AuditEvent, EvidenceItem, Incident, Report } from '../shared/types'
import { Empty, ErrorBox, Icon, Loading, Pill } from '../shared/ui'

export const STEPS = ['Incident', 'Evidence', 'Localization', 'Diagnosis', 'Patch', 'Verification', 'Engineer review', 'Final result'] as const

export function demoHref(caseId?: string, step = 0) {
  return caseId ? `#/demo/${encodeURIComponent(caseId)}${step ? `?step=${step}` : ''}` : '#/demo'
}

/** Guided demo: walks one real recorded investigation through the eight stages. Nothing is simulated:
 *  every panel renders the stored incident, evidence, audit events and report from the API. */
export function GuidedDemo({ caseId, step }: { caseId: string | null; step: number }) {
  const cases = useApi<DemoCase[]>('/insights/demo-cases')
  const sys = useApi<SystemInfo>('/insights/system')
  const [presenter, setPresenter] = useState(false)
  if (cases.error) return <ErrorBox onRetry={cases.reload}>Could not load the demo cases: {cases.error}</ErrorBox>
  if (!cases.data) return <Loading label="Loading demo cases…" />
  const c = caseId ? cases.data.find((x) => x.case_id === caseId) : null
  if (caseId && !c) return <Empty title={`No demo case ${caseId}`}><a href="#/demo">Choose a case</a></Empty>
  return (
    <div className={presenter ? 'pg-presenter' : ''}>
      <div className="pg-hero">
        <div className="titles">
          <h1>Guided Demo</h1>
          <div className="sub">
            {c ? `${c.case_id} · ${c.service} · ${c.why}` : 'Pick a recorded investigation and walk through it stage by stage.'}
          </div>
        </div>
        {c && (
          <>
            <button className="btn" onClick={() => setPresenter((p) => !p)} aria-pressed={presenter}>
              <Icon name="layers" /> {presenter ? 'Exit presenter mode' : 'Presenter mode'}
            </button>
            <a className="btn" href="#/demo">
              <Icon name="refresh" /> Restart
            </a>
          </>
        )}
      </div>
      {!c ? <CasePicker cases={cases.data} sys={sys.data} /> : <Walkthrough c={c} step={Math.min(Math.max(step, 0), STEPS.length - 1)} sys={sys.data} />}
    </div>
  )
}

function CasePicker({ cases, sys }: { cases: DemoCase[]; sys: SystemInfo | null }) {
  const [pick, setPick] = useState<string>(cases.find((c) => c.case_id === 'tfa4-086')?.case_id ?? cases[0]?.case_id)
  return (
    <>
      <div className="pg-callout" role="note">
        <Icon name="info" />
        <span>
          These are <strong>recorded</strong> investigations from the D4 evaluation (GLM-5.3-Flash on Baseten, condition G1). The demo
          replays what was stored; it does not call a model.{' '}
          {sys?.model_calls_enabled ? (
            <>
              This deployment can also run <a href="#/incidents/new">a live investigation</a>.
            </>
          ) : (
            'Live investigations are disabled on this deployment.'
          )}
        </span>
      </div>
      <div className="pg-cases" role="list">
        {cases.map((c) => (
          <button key={c.case_id} className="pg-case" aria-pressed={pick === c.case_id} onClick={() => setPick(c.case_id)} role="listitem">
            <div className="pg-tags">
              <Pill tone="accent">Recorded</Pill>
              <Pill tone="none">{c.case_id}</Pill>
              <Pill tone="none">{c.service}</Pill>
              {c.difficulty && <Pill tone="none">{c.difficulty}</Pill>}
            </div>
            <h3>{c.incident_text}</h3>
            <p>{c.why}</p>
            <div className="muted" style={{ fontSize: 12 }}>
              Outcome: {c.outcome ?? 'no patch'} · fault family {c.fault_family ?? '—'}
            </div>
          </button>
        ))}
      </div>
      <div style={{ display: 'flex', justifyContent: 'center', marginTop: 18 }}>
        <a className="btn btn-primary" href={demoHref(pick)}>
          Start demo <Icon name="chevron-right" />
        </a>
      </div>
    </>
  )
}

interface Loaded {
  incident: Incident
  v: WorkspaceView
}

function Walkthrough({ c, step, sys }: { c: DemoCase; step: number; sys: SystemInfo | null }) {
  const [d, setD] = useState<Loaded | null>(null)
  const [error, setError] = useState<string | null>(null)
  const id = c.incident_id

  const load = useCallback(async () => {
    try {
      const [incident, report, evidence, events] = await Promise.all([
        apiGet<Incident>(`/incidents/${id}`),
        apiGet<Report>(`/incidents/${id}/report`),
        apiGet<EvidenceItem[]>(`/incidents/${id}/evidence`),
        apiGet<AuditEvent[]>(`/incidents/${id}/events`).catch(() => null),
      ])
      setD({ incident, v: workspaceView(incident, { report, evidence, events }) })
      setError(null)
    } catch (e) {
      setError(errorMessage(e))
    }
  }, [id])
  useEffect(() => {
    load()
  }, [load])

  const go = useCallback((n: number) => (window.location.hash = demoHref(c.case_id, n).slice(1)), [c.case_id])
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return
      if (e.key === 'ArrowRight' && step < STEPS.length - 1) go(step + 1)
      if (e.key === 'ArrowLeft' && step > 0) go(step - 1)
    }
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [step, go])

  return (
    <>
      <section className="card" aria-label="Demo progress" style={{ marginBottom: 16 }}>
        <nav className="pg-steps" aria-label="Demo steps">
          {STEPS.map((s, i) => (
            <button key={s} className="pg-step" data-s={i < step ? 'done' : i === step ? 'current' : 'todo'} aria-current={i === step ? 'step' : undefined} onClick={() => go(i)}>
              <span className="n">{i < step ? <Icon name="check" size={14} /> : i + 1}</span>
              <span className="l">{s}</span>
            </button>
          ))}
        </nav>
      </section>
      {error && <ErrorBox onRetry={load}>Could not load the recorded investigation {id.slice(0, 8)}: {error}</ErrorBox>}
      {!d && !error && <Loading label="Loading the recorded investigation…" />}
      {d && (
        <div className="pg-demo">
          <aside className="card pg-narr" aria-labelledby="narr-h">
            <div className="pad">
              <div className="kicker">
                Step {step + 1} of {STEPS.length}
              </div>
              <h2 id="narr-h">{STEPS[step]}</h2>
              <Narration step={step} c={c} d={d} />
            </div>
            <div className="nav">
              <button className="btn" disabled={step === 0} onClick={() => go(step - 1)}>
                ← Back
              </button>
              {step < STEPS.length - 1 ? (
                <button className="btn btn-primary" onClick={() => go(step + 1)}>
                  Next →
                </button>
              ) : (
                <a className="btn btn-primary" href="#/demo">
                  Another case
                </a>
              )}
            </div>
          </aside>
          <div className="pg-stage" key={step}>
            <Stage step={step} c={c} d={d} reload={load} sys={sys} />
          </div>
        </div>
      )}
    </>
  )
}

/** Where the error surfaced: the last stack frame, else the logger of the first log line. */
export function errorLocation(c: DemoCase): string | null {
  const frames = [...c.stack_trace.matchAll(/File "([^"]+)", line (\d+), in (\S+)/g)]
  if (frames.length) {
    const f = frames[frames.length - 1]
    return `${f[1]}:${f[2]} in ${f[3]}`
  }
  const log = Array.isArray(c.logs) ? c.logs[0] : c.logs
  const m = log ? /^\s*(?:ERROR|WARNING|CRITICAL|INFO)\s+([\w.]+)/.exec(log) : null
  return m ? `logger ${m[1]}` : null
}

function Narration({ step, c, d }: { step: number; c: DemoCase; d: Loaded }) {
  const { v } = d
  const rc = v.rc
  const items: ReactNode[][] = [
    [
      <>A user-facing symptom arrives: <em>{c.title}</em></>,
      <>The incident is locked to snapshot <code>{v.report.header.base_sha?.slice(0, 10) ?? '—'}</code> so every later step reads the same code.</>,
      c.challenge_tags.length ? <>Why it is hard: {c.challenge_tags.join(', ').replace(/_/g, ' ')}.</> : null,
    ],
    [
      <>{v.evidence.length} evidence items were collected, each hashed (SHA-256) and labelled with its origin.</>,
      <>Only evidence the agent may see is used; dataset labels stay hidden.</>,
    ],
    [
      <>Hybrid retrieval ranks code chunks by embedding similarity, an evidence-anchored graph walk and semantic anchors.</>,
      <>The error shows at <code>{errorLocation(c) ?? 'the symptom text'}</code>; the root cause can sit several hops away along the call and config graph.</>,
      v.ranked.length ? <>{v.ranked.length} ranked hits were packed into the model context.</> : null,
    ],
    [
      <>Diagnosis status <strong>{rc.status}</strong>{rc.cause_class ? <> · class <code>{rc.cause_class}</code></> : null}.</>,
      rc.target ? <>Target: <code>{rc.target}</code></> : <>No target: the agent abstained rather than guess.</>,
      <>The diagnosis must cite evidence ids; a config key must appear in the evidence or it is rejected.</>,
    ],
    [
      v.patch ? <>A {v.files.length}-file patch was proposed. Its SHA-256 binds the later review to exactly this diff.</> : <>No patch was proposed for this case.</>,
      v.patch ? <>A scope check rejects edits outside the diagnosed symbol or config key.</> : null,
    ],
    [
      v.runs.length ? <>{v.runs.length} sandbox validation run(s): {v.runs.map((r) => `${r.passed} passed, ${r.failed} failed`).join('; ')}.</> : <>No sandbox run was recorded.</>,
      <>Hidden tests the agent never saw decide the final verdict in the evaluation.</>,
    ],
    [
      <>An engineer approves, requests changes or rejects. The decision is bound to the patch hash shown.</>,
      <>Approval records a decision only; nothing is merged or deployed.</>,
    ],
    [
      <>Recorded outcome: <strong>{c.outcome ?? 'no patch'}</strong>.</>,
      <>Compare the diagnosis with the dataset label on the right.</>,
    ],
  ]
  return (
    <ul>
      {items[step].filter(Boolean).map((x, i) => (
        <li key={i}>{x}</li>
      ))}
    </ul>
  )
}

function Stage({ step, c, d, reload, sys }: { step: number; c: DemoCase; d: Loaded; reload: () => void; sys: SystemInfo | null }) {
  const { v, incident } = d
  const gt = c.ground_truth
  switch (step) {
    case 0:
      return (
        <div className="pg-col">
          <IncidentColumn v={v} polling={false} />
          {(c.stack_trace || c.logs) && (
            <section className="card" aria-labelledby="st-raw">
              <header>
                <h2 id="st-raw">Raw signals</h2>
              </header>
              <div className="pad" style={{ display: 'grid', gap: 10 }}>
                {c.logs && <pre className="pg-pre">{Array.isArray(c.logs) ? c.logs.join('\n') : c.logs}</pre>}
                {c.stack_trace && <pre className="pg-pre">{c.stack_trace}</pre>}
              </div>
            </section>
          )}
        </div>
      )
    case 1:
      return <EvidenceSources v={v} />
    case 2:
      return (
        <div className="pg-col">
          <section className="card" aria-labelledby="st-loc">
            <header>
              <h2 id="st-loc">Error location vs root-cause location</h2>
            </header>
            <dl className="pg-kv" style={{ paddingTop: 12 }}>
              <dt>Error surfaced</dt>
              <dd className="mono">{errorLocation(c) ?? 'not stated in the incident'}</dd>
              <dt>Agent's root cause</dt>
              <dd className="mono">{v.rc.target ?? 'none (abstained)'}</dd>
            </dl>
            {gt.dependency_path.length > 0 && (
              <>
                <div className="pg-chain" aria-label="Dependency chain">
                  {gt.dependency_path.map((h, i) => (
                    <span key={i} style={{ display: 'contents' }}>
                      {i > 0 && <Icon name="chevron-right" size={14} />}
                      <span className={`hop ${i === 0 ? 'first' : i === gt.dependency_path.length - 1 ? 'last' : ''}`}>{h}</span>
                    </span>
                  ))}
                </div>
                <p className="muted" style={{ fontSize: 12, padding: '0 16px 14px', margin: 0 }}>
                  Dependency chain from the dataset label ({gt.distance} hops), hidden from the agent during the run.
                </p>
              </>
            )}
          </section>
          <section className="card" aria-labelledby="st-hits">
            <header>
              <h2 id="st-hits">Ranked retrieval hits</h2>
            </header>
            <HitPath hits={v.ranked} snapshot={v.report.header.base_sha} />
          </section>
        </div>
      )
    case 3:
      return <ContextColumn v={v} incident={incident} />
    case 4:
      return v.patch ? (
        <section className="card" aria-labelledby="st-diff">
          <header>
            <h2 id="st-diff">Proposed patch</h2>
            <span className="meta mono">sha256 {v.patch.sha256.slice(0, 12)}…</span>
          </header>
          <DiffView diff={v.patch.diff} />
        </section>
      ) : (
        <Empty title="No patch was proposed">
          <p>{v.abstainReason ?? 'The diagnosis did not support a code or config change, so the agent stopped here.'}</p>
        </Empty>
      )
    case 5:
      return (
        <section className="card" aria-labelledby="st-val">
          <header>
            <h2 id="st-val">Sandbox validation</h2>
            <Pill tone={v.tb.tone === 'ok' ? 'ok' : v.tb.tone === 'bad' ? 'bad' : 'none'}>{v.tb.label}</Pill>
          </header>
          {v.runs.length === 0 ? (
            <Empty title="No validation run recorded" compact />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Attempt</th>
                    <th>Suite</th>
                    <th className="num">Passed</th>
                    <th className="num">Failed</th>
                    <th>Outcome</th>
                  </tr>
                </thead>
                <tbody>
                  {v.runs.map((r, i) => (
                    <tr key={i}>
                      <td>{r.attempt}</td>
                      <td>{r.suite}</td>
                      <td className="num">{r.passed}</td>
                      <td className="num">{r.failed}</td>
                      <td>{r.outcome}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="muted" style={{ fontSize: 12, padding: '10px 16px 14px', margin: 0 }}>
            Evaluation verdict for this case (hidden tests included): <strong>{c.outcome ?? 'no patch'}</strong>.
          </p>
        </section>
      )
    case 6:
      return (
        <section className="card" aria-labelledby="st-rev">
          <header>
            <h2 id="st-rev">Engineer review</h2>
            <StateBadge state={incident.state} />
          </header>
          {sys?.showcase && (
            <div className="pad">
              <div className="notice warn-box" role="note">
                This is the real review form. On the read-only showcase the server refuses the submission with HTTP 403.
              </div>
            </div>
          )}
          <ReviewPanel incidentId={incident.id} state={incident.state} patchSha256={v.patch?.sha256 ?? null} review={v.report.review} onChanged={reload} />
        </section>
      )
    default:
      return (
        <div className="pg-col">
          <section className="card" aria-labelledby="st-fin">
            <header>
              <h2 id="st-fin">Agent vs dataset label</h2>
            </header>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th />
                    <th>Agent (recorded run)</th>
                    <th>Dataset label</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Cause class</td>
                    <td>{v.rc.cause_class ?? '—'}</td>
                    <td>{gt.cause_class}</td>
                  </tr>
                  <tr>
                    <td>Target</td>
                    <td className="mono cell-wrap">{v.rc.target ?? '—'}</td>
                    <td className="mono cell-wrap">{[...gt.gold_symbols, ...gt.gold_config_keys].join(', ') || '—'}</td>
                  </tr>
                  <tr>
                    <td>Files</td>
                    <td className="mono cell-wrap">{v.patch?.paths.join(', ') ?? 'no patch'}</td>
                    <td className="mono cell-wrap">{gt.gold_files.join(', ') || '—'}</td>
                  </tr>
                  <tr>
                    <td>Outcome</td>
                    <td colSpan={2}>
                      <strong>{c.outcome ?? 'no patch (expected for this control case)'}</strong>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <dl className="pg-kv" style={{ paddingTop: 12 }}>
              <dt>Model</dt>
              <dd>
                {c.run.model} via {c.run.provider}, condition {c.run.condition}
              </dd>
              <dt>Tokens</dt>
              <dd>
                {c.run.tokens_in.toLocaleString()} in / {c.run.tokens_out.toLocaleString()} out · {(c.run.latency_ms / 1000).toFixed(1)}s model time
              </dd>
            </dl>
          </section>
          <a className="btn" href={incidentHref(incident.id)} style={{ justifySelf: 'start' }}>
            Open the full investigation workspace <Icon name="external" size={12} />
          </a>
        </div>
      )
  }
}
