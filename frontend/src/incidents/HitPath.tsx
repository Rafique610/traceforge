import type { AuditEvent } from '../shared/types'
import { Empty, Icon } from '../shared/ui'
import { parseReason } from './pipeline'

export interface RankedHit {
  path: string
  kind: string
  start_line: number
  end_line: number
  score: number
  reasons: string[]
}

/** Ranked hits recorded by the CONTEXT_RETRIEVED audit event (payload.ranked), or [] when absent. */
export function rankedHits(events: AuditEvent[] | null): RankedHit[] {
  const ev = events?.find((e) => e.to_state === 'CONTEXT_RETRIEVED')
  const r = ev?.payload?.ranked
  return Array.isArray(r) ? (r as RankedHit[]) : []
}

const REASON_LABEL: Record<string, string> = {
  cos: 'cos',
  evidence_graph: 'evidence graph',
  semantic_graph: 'semantic graph',
  final: 'hybrid rank',
}

/** One retrieval reason: hybrid scores become labelled chips; any other reason is shown verbatim. */
function Reason({ r }: { r: string }) {
  const p = parseReason(r)
  if (!p) return <span className="reason">{r}</span>
  return (
    <span className={`rchip rchip-${p.name}`} title={r}>
      {REASON_LABEL[p.name] ?? p.name}
      {p.score != null && <b>{p.score.toFixed(3)}</b>}
      {p.hops != null && <span className="muted">{p.hops} hop{p.hops === 1 ? '' : 's'}</span>}
    </span>
  )
}

/** Why each hit was retrieved: file location, hybrid scores and provenance (the locked snapshot it came from). */
export function HitPath({ hits, snapshot }: { hits: RankedHit[]; snapshot?: string | null }) {
  if (hits.length === 0) {
    return (
      <Empty title="No ranked hits recorded" compact>
        Retrieval has not run for this incident, or it ran before hits were recorded.
      </Empty>
    )
  }
  const max = Math.max(...hits.map((h) => h.score || 0), 1e-9)
  return (
    <ol className="hits" aria-label="Retrieved hits">
      {hits.map((h, i) => (
        <li key={`${h.path}:${h.start_line}:${i}`}>
          <div className="hit-head">
            <span className="hit-rank">#{i + 1}</span>
            <Icon name="file" size={14} />
            <span className="mono hit-path">
              {h.path}:{h.start_line}-{h.end_line}
            </span>
            <span className="tag">{h.kind}</span>
            <span className="hit-score">
              <svg viewBox="0 0 40 6" width="40" height="6" aria-hidden="true">
                <rect x="0" y="0" width="40" height="6" rx="3" className="bar-bg" />
                <rect x="0" y="0" width={Math.max(2, ((h.score || 0) / max) * 40)} height="6" rx="3" className="bar-fill" />
              </svg>
              <span className="muted">score {h.score.toFixed(2)}</span>
            </span>
          </div>
          <div className="hit-why" aria-label={`Why hit ${i + 1} was retrieved`}>
            {h.reasons.map((r, j) => (
              <span key={j}>
                {j > 0 && <span className="arrow"> → </span>}
                <Reason r={r} />
              </span>
            ))}
          </div>
          {snapshot !== undefined && (
            <div className="hit-prov muted">provenance: repository snapshot {snapshot ? <span className="mono">@{snapshot.slice(0, 8)}</span> : '(base SHA not recorded)'}</div>
          )}
        </li>
      ))}
    </ol>
  )
}
