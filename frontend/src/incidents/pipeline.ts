import type { AuditEvent, Report } from '../shared/types'

export type StageStatus = 'done' | 'active' | 'warn' | 'fail' | 'idle'

export interface Stage {
  key: 'evidence' | 'retrieval' | 'diagnosis' | 'patch' | 'sandbox' | 'review'
  title: string
  status: StageStatus
  /** Short status text, e.g. "Done", "Not run". */
  label: string
  /** Real detail taken from an audit event payload or the report (counts, reasons, reviewer). */
  detail?: string
  /** ISO timestamp of the audit event that completed the stage, when one exists. */
  at?: string
}

const RANK: Record<string, number> = {
  CREATED: 0,
  SNAPSHOT_LOCKED: 1,
  EVIDENCE_COLLECTED: 2,
  CONTEXT_RETRIEVED: 3,
  DIAGNOSED: 4,
  INCONCLUSIVE: 4,
  PATCH_PROPOSED: 5,
  VALIDATING: 6,
  VERIFIED: 7,
  UNVERIFIED: 7,
  REVIEW_PENDING: 8,
  REVIEWED: 9,
  CLOSED: 10,
}

const num = (v: unknown): number | null => (typeof v === 'number' ? v : null)
const str = (v: unknown): string | null => (typeof v === 'string' && v ? v : null)

/**
 * Build the six pipeline stages from REAL data only: the audit trail (state transitions with timestamps) when
 * available, otherwise the current incident state plus the report. A stage with no evidence that it ran is "Not run".
 */
export function deriveStages(state: string, events: AuditEvent[] | null, report: Report): Stage[] {
  const hit = (s: string) => events?.find((e) => e.to_state === s)
  const rank = RANK[state] ?? 0
  const fallbackReached = (s: string) => rank >= (RANK[s] ?? 99) && !(s === 'DIAGNOSED' && state === 'INCONCLUSIVE')

  const reached = (s: string) => (events ? !!hit(s) : fallbackReached(s))
  const notRun = (key: Stage['key'], title: string): Stage => ({ key, title, status: 'idle', label: 'Not run' })

  // 1 Evidence collection
  const ev = hit('EVIDENCE_COLLECTED')
  const items = num(ev?.payload.items)
  const evidence: Stage = reached('EVIDENCE_COLLECTED')
    ? { key: 'evidence', title: 'Evidence collection', status: 'done', label: 'Done', at: ev?.created_at, detail: items != null ? `${items} items` : undefined }
    : notRun('evidence', 'Evidence collection')

  // 2 Retrieval
  const ctx = hit('CONTEXT_RETRIEVED')
  const hits = num(ctx?.payload.hits)
  const retrieval: Stage = reached('CONTEXT_RETRIEVED')
    ? { key: 'retrieval', title: 'Retrieval', status: 'done', label: 'Done', at: ctx?.created_at, detail: hits != null ? `${hits} hits` : undefined }
    : notRun('retrieval', 'Retrieval')

  // 3 Diagnosis
  const dg = hit('DIAGNOSED')
  const inc = hit('INCONCLUSIVE')
  let diagnosis: Stage
  if (events ? !!dg : fallbackReached('DIAGNOSED') && (rank < 8 || report.root_cause.status === 'SUPPORTED' || report.root_cause.status === 'RUNTIME_DEPENDENCY'))
    diagnosis = {
      key: 'diagnosis',
      title: 'Diagnosis',
      status: 'done',
      label: report.root_cause.status === 'RUNTIME_DEPENDENCY' ? 'Runtime dependency' : 'Done',
      at: dg?.created_at,
      detail: report.root_cause.cause_class ?? undefined,
    }
  else if (events ? !!inc : state === 'INCONCLUSIVE' || (rank >= 8 && report.root_cause.status === 'INCONCLUSIVE'))
    diagnosis = { key: 'diagnosis', title: 'Diagnosis', status: 'warn', label: 'Inconclusive', at: inc?.created_at }
  else diagnosis = notRun('diagnosis', 'Diagnosis')

  // 4 Patch generation
  const pp = hit('PATCH_PROPOSED')
  const rp = hit('REVIEW_PENDING')
  let patch: Stage
  if (events ? !!pp : report.patch !== null || rank >= 5 && rank < 8)
    patch = { key: 'patch', title: 'Patch generation', status: 'done', label: 'Patch proposed', at: pp?.created_at, detail: report.patch ? `${report.patch.paths.length} file(s)` : undefined }
  else if (diagnosis.status === 'done' && (events ? !!rp : rank >= 8)) {
    const reason = str(rp?.payload.reason)
    patch = {
      key: 'patch',
      title: 'Patch generation',
      status: 'warn',
      label: 'No patch',
      at: rp?.created_at,
      detail: reason ?? (report.root_cause.status === 'RUNTIME_DEPENDENCY' ? 'runtime dependency, nothing to patch' : undefined),
    }
  } else patch = notRun('patch', 'Patch generation')

  // 5 Sandbox verification
  const ver = hit('VERIFIED')
  const unv = hit('UNVERIFIED')
  const val = hit('VALIDATING')
  let sandbox: Stage
  if (events ? !!ver : state === 'VERIFIED')
    sandbox = { key: 'sandbox', title: 'Sandbox verification', status: 'done', label: 'Verified', at: ver?.created_at }
  else if (events ? !!unv : state === 'UNVERIFIED')
    sandbox = { key: 'sandbox', title: 'Sandbox verification', status: 'fail', label: 'Unverified', at: unv?.created_at }
  else if (events ? !!val : state === 'VALIDATING')
    sandbox = { key: 'sandbox', title: 'Sandbox verification', status: 'active', label: 'Running', at: val?.created_at }
  else sandbox = notRun('sandbox', 'Sandbox verification')

  // 6 Human review
  const rev = report.review
  let review: Stage
  if (rev)
    review = {
      key: 'review',
      title: 'Human review',
      status: rev.decision === 'approve' ? 'done' : 'warn',
      label: rev.decision === 'approve' ? 'Approved' : 'Rejected',
      at: rev.created_at,
      detail: `by ${rev.reviewer}`,
    }
  else if (state === 'REVIEW_PENDING')
    review = { key: 'review', title: 'Human review', status: 'active', label: 'Awaiting review', at: rp?.created_at }
  else if (state === 'REVIEWED' || state === 'CLOSED')
    review = { key: 'review', title: 'Human review', status: 'done', label: 'Reviewed', at: hit('REVIEWED')?.created_at }
  else review = notRun('review', 'Human review')

  return [evidence, retrieval, diagnosis, patch, sandbox, review]
}

// ---------------------------------------------------------------------------------------------------------------
// Nine-stage workflow of the revised architecture, derived ONLY from incident state, audit events and the report.
// Stages the backend does not report on (no event, no payload field) say "Not reported"; nothing is inferred.
// ---------------------------------------------------------------------------------------------------------------

export interface WorkflowStage {
  key: string
  title: string
  status: StageStatus
  label: string
  detail?: string
  at?: string
}

/** Parsed hybrid-retrieval reason ("hybrid:cos=0.512", "hybrid:evidence_graph=0.300 hops=2"), or null. */
export function parseReason(r: string): { name: string; score: number | null; hops: number | null } | null {
  const m = /^hybrid:([a-z_]+)(?:=(-?[\d.]+))?(?:\s+hops=(\d+))?$/.exec(r.trim())
  if (!m) return null
  return { name: m[1], score: m[2] != null ? Number(m[2]) : null, hops: m[3] != null ? Number(m[3]) : null }
}

/** The ranked hits the CONTEXT_RETRIEVED event recorded (payload.ranked), or []. */
function rankedOf(events: AuditEvent[] | null): { score: number; reasons: string[] }[] {
  const r = events?.find((e) => e.to_state === 'CONTEXT_RETRIEVED')?.payload?.ranked
  return Array.isArray(r) ? (r as { score: number; reasons: string[] }[]) : []
}

/** States in which the backend still has work to do on its own. */
export const RUNNING_STATES = new Set([
  'SNAPSHOT_LOCKED',
  'EVIDENCE_COLLECTED',
  'CONTEXT_RETRIEVED',
  'DIAGNOSED',
  'PATCH_PROPOSED',
  'VALIDATING',
  'VERIFIED',
])

export function failureEvent(events: AuditEvent[] | null): AuditEvent | undefined {
  return [...(events ?? [])].reverse().find((e) => e.event_type === 'investigation_failed')
}

export function deriveWorkflow(
  incident: { state: string; created_at: string; base_sha: string | null; source: string },
  events: AuditEvent[] | null,
  report: Report,
): WorkflowStage[] {
  const six = deriveStages(incident.state, events, report)
  const [evidence, retrieval, diagnosis, patch, sandbox, review] = six
  const ranked = rankedOf(events)
  const reasons = ranked.flatMap((h) => (Array.isArray(h.reasons) ? h.reasons : []))
  const retrievalRan = retrieval.status === 'done'
  const notReported = (key: string, title: string): WorkflowStage => ({
    key,
    title,
    status: 'idle',
    label: retrievalRan ? 'Not reported' : 'Not run',
  })

  const snap = events?.find((e) => e.to_state === 'SNAPSHOT_LOCKED')
  const intake: WorkflowStage = {
    key: 'intake',
    title: 'Incident intake',
    status: 'done',
    label: snap ? 'Snapshot locked' : 'Received',
    detail: incident.base_sha ? `${incident.source} · ${incident.base_sha.slice(0, 8)}` : incident.source,
    at: snap?.created_at ?? incident.created_at,
  }

  const anchorReasons = reasons.filter((r) => /anchor/i.test(r))
  const anchor: WorkflowStage = anchorReasons.length
    ? { key: 'anchor', title: 'Semantic anchor discovery', status: 'done', label: 'Done', detail: `${anchorReasons.length} anchor reasons` }
    : notReported('anchor', 'Semantic anchor discovery')

  const graphReasons = reasons.map(parseReason).filter((p) => p && (p.name === 'evidence_graph' || p.name === 'semantic_graph'))
  const graph: WorkflowStage = retrievalRan
    ? {
        ...retrieval,
        key: 'graph',
        title: 'Hierarchical & graph-guided retrieval',
        detail: [retrieval.detail, graphReasons.length ? `${graphReasons.length} graph-scored` : null].filter(Boolean).join(' · ') || undefined,
      }
    : { ...retrieval, key: 'graph', title: 'Hierarchical & graph-guided retrieval' }

  const ranking: WorkflowStage = ranked.length
    ? {
        key: 'ranking',
        title: 'Evidence ranking',
        status: 'done',
        label: 'Ranked',
        detail: `${ranked.length} ranked · top ${typeof ranked[0].score === 'number' ? ranked[0].score.toFixed(2) : '—'}`,
        at: retrieval.at,
      }
    : notReported('ranking', 'Evidence ranking')

  const wf: WorkflowStage[] = [
    intake,
    anchor,
    { ...evidence, title: 'Evidence retrieval' },
    graph,
    ranking,
    { ...diagnosis, title: 'Diagnosis / abstention', label: diagnosis.label === 'Inconclusive' ? 'Abstained' : diagnosis.label },
    patch,
    { ...sandbox, title: 'Sandbox validation', label: sandbox.label === 'Running' ? 'Running tests' : sandbox.label },
    { ...review, title: 'Engineer review' },
  ]

  // A recorded failure marks the first stage that had not completed; a running backend marks it active.
  const failed = failureEvent(events)
  const order = ['intake', 'evidence', 'graph', 'diagnosis', 'patch', 'sandbox', 'review']
  const next = order.map((k) => wf.find((s) => s.key === k)!).find((s) => s.status === 'idle')
  if (next && failed) {
    next.status = 'fail'
    next.label = 'Failed'
    next.detail = typeof failed.payload.error === 'string' ? failed.payload.error : undefined
    next.at = failed.created_at
  } else if (next && RUNNING_STATES.has(incident.state)) {
    next.status = 'active'
    next.label = 'In progress'
  }
  return wf
}
