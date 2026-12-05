import type { EvidenceItem, ValidationView } from '../shared/types'

export interface IncidentFacts {
  errorType: string | null
  message: string | null
  location: string | null
  func: string | null
  stack: EvidenceItem | null
  logs: EvidenceItem[]
  firstSeen: string | null
}

const ERR = /\b([A-Z][A-Za-z0-9_]*(?:Error|Exception|Exit|Interrupt|Timeout|Failure))\b:?\s*(.*)/

/**
 * Incident facts read from the stored symptom and evidence text only. Anything not literally present returns null
 * (the UI then says "not available"); nothing is guessed.
 */
export function incidentFacts(symptom: string | null, evidence: EvidenceItem[]): IncidentFacts {
  const stack = evidence.find((e) => /trace/i.test(e.kind) || /Traceback \(most recent call last\)|^\s+at .+\(.+:\d+\)/m.test(e.content)) ?? null
  const texts = [stack?.content, symptom, ...evidence.map((e) => e.content)].filter((t): t is string => !!t)
  let errorType: string | null = null
  let message: string | null = null
  for (const t of texts) {
    const lines = t.split('\n').reverse()
    const hit = lines.map((l) => ERR.exec(l)).find(Boolean)
    if (hit) {
      errorType = hit[1]
      message = hit[2]?.trim() || null
      break
    }
  }
  // Python frames: File "x.py", line 12, in func  — take the innermost (last) frame.
  let location: string | null = null
  let func: string | null = null
  if (stack) {
    const frames = [...stack.content.matchAll(/File "([^"]+)", line (\d+), in ([\w<>.]+)/g)]
    const last = frames[frames.length - 1]
    if (last) {
      location = `${last[1]}:${last[2]}`
      func = last[3]
    }
  }
  if (!location) {
    const p = evidence.find((e) => e.path)
    if (p) location = `${p.path}${p.line != null ? `:${p.line}` : ''}`
  }
  const logs = evidence.filter((e) => /log/i.test(e.kind))
  const ts = evidence.map((e) => e.ts).filter((t): t is string => !!t).sort()
  return { errorType, message, location, func, stack, logs, firstSeen: ts[0] ?? null }
}

export interface RunCounts {
  executed: number
  passed: number
  failed: number
  skipped: number | null
  errors: { name: string; text: string }[]
  files: string[]
}

const s = (v: unknown) => (typeof v === 'string' ? v : null)

/** Counts and failure output of one validation run, from the fields the API returned. */
export function runCounts(r: ValidationView): RunCounts {
  const outcomes = r.tests.map((t) => s(t.outcome) ?? s(t.status) ?? '')
  const skippedN = outcomes.filter((o) => /skip/i.test(o)).length
  const errors = r.tests
    .map((t) => ({ name: s(t.name) ?? s(t.nodeid) ?? s(t.test) ?? '', text: s(t.message) ?? s(t.longrepr) ?? s(t.error) ?? s(t.output) ?? '' }))
    .filter((e) => e.text)
  const files = [
    ...new Set(
      r.tests
        .map((t) => s(t.nodeid) ?? s(t.name) ?? s(t.file) ?? '')
        .map((n) => n.split('::')[0])
        .filter((n) => /\.(py|ts|js|go|rb|java)$/.test(n)),
    ),
  ]
  return {
    executed: r.passed + r.failed + skippedN,
    passed: r.passed,
    failed: r.failed,
    skipped: r.tests.length ? skippedN : null,
    errors,
    files,
  }
}
