import { parseDiff } from '../shared/DiffView'
import type { AuditEvent, EvidenceItem, Incident, Report } from '../shared/types'
import { incidentFacts } from './facts'
import { rankedHits } from './HitPath'
import { pickStr, reviewBadge, testsBadge, val } from './parts'
import { RUNNING_STATES, deriveStages, deriveWorkflow, failureEvent } from './pipeline'

export interface WorkspaceData {
  report: Report
  evidence: EvidenceItem[]
  /** null when the audit trail could not be loaded; the stepper then falls back to state + report. */
  events: AuditEvent[] | null
}

const POLLING_STATES = RUNNING_STATES

/** Everything the workspace shows, derived from the real incident, report, evidence and audit events. */
export function workspaceView(incident: Incident, data: WorkspaceData) {
  const { report, evidence, events } = data
  const rc = report.root_cause
  const patch = report.patch
  const withPath = evidence.filter((e) => e.path)
  const polling = POLLING_STATES.has(incident.state)
  const stages = deriveStages(incident.state, events, report)
  const workflow = deriveWorkflow(incident, events, report)
  const payloadsOf = (...states: string[]) => (events ?? []).filter((e) => e.to_state && states.includes(e.to_state)).map((e) => e.payload)
  const diagPayloads = payloadsOf('DIAGNOSED', 'INCONCLUSIVE', 'REVIEW_PENDING')
  const rationale = pickStr(payloadsOf('DIAGNOSED'), ['rationale'])
  const abstainReason = pickStr(payloadsOf('INCONCLUSIVE', 'REVIEW_PENDING'), ['failure_reason', 'reason'])
  const retrieval = events?.find((e) => e.to_state === 'CONTEXT_RETRIEVED')
  const hits = typeof retrieval?.payload.hits === 'number' ? retrieval.payload.hits : null
  const ranked = rankedHits(events)
  const files = patch ? parseDiff(patch.diff).filter((f) => f.lines.length > 0) : []
  const verified = incident.state === 'VERIFIED'
  const unverified = incident.state === 'UNVERIFIED'
  const failed = failureEvent(events)
  const lastRun = report.validation_runs[report.validation_runs.length - 1]
  const testsFailed = unverified || (lastRun ? lastRun.failed > 0 : false)
  const contradicting = [...new Set(report.hypotheses.flatMap((h) => h.contradicting_ids))]
  const supporting = [...new Set([...rc.evidence_ids, ...report.hypotheses.flatMap((h) => h.supporting_ids)])]
  const rb = reviewBadge(report, incident.state)
  const tb = testsBadge(report, incident.state)

  const facts = incidentFacts(report.symptom, evidence)
  const runs = report.validation_runs
  const confirmedPass = tb.label === 'Tests passed'
  const usage = report.model_usage ?? {}
  const u = (k: string) => (usage[k] != null ? val(usage[k]) : null)
  const patchPaths = new Set(patch?.paths ?? [])
  const contextHits = ranked.filter((h) => patchPaths.has(h.path))
  const nextSteps: string[] =
    incident.state === 'CREATED'
      ? [incident.case_id ? 'Start the investigation.' : 'This incident cannot be investigated: it is not a lab bug.', 'Add guidance first if you already know something the agent should use.']
      : polling
        ? ['The agent is working; this page updates every 2 s.', 'You can add guidance now; it is used by the next run.']
        : incident.state === 'REVIEW_PENDING'
          ? patch
            ? ['Read the diff and the validation result.', 'Approve, request changes or reject. Approval only records a decision.']
            : ['No patch was proposed: review the diagnosis or abstention.', 'Add evidence as guidance if something is missing.']
          : incident.state === 'INCONCLUSIVE'
            ? ['The agent abstained. Add the missing evidence as guidance.']
            : report.review
              ? ['A decision is recorded. Applying any change is a separate, manual step.']
              : ['No action is open in this state.']


  return { report, evidence, events, rc, patch, withPath, polling, stages, workflow, diagPayloads, rationale, abstainReason, retrieval, hits, ranked, files, verified, unverified, failed, lastRun, testsFailed, contradicting, supporting, rb, tb, facts, runs, confirmedPass, u, contextHits, nextSteps }
}

export type WorkspaceView = ReturnType<typeof workspaceView>
