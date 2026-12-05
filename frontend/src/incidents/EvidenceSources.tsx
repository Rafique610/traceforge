import { useState } from 'react'
import { Icon } from '../shared/ui'
import { HitPath } from './HitPath'
import type { WorkspaceView } from './view'

const base = (p: string) => p.split('/').pop() ?? p
const SHOWN = 5

/**
 * Evidence Sources strip: the ranked retrieval hits recorded by the backend. The percentage is each hit's
 * hybrid score relative to the top hit (stated in the tooltip), not a probability.
 */
export function EvidenceSources({ v }: { v: WorkspaceView }) {
  const { ranked, report, withPath, hits } = v
  const [all, setAll] = useState(false)
  const max = Math.max(...ranked.map((h) => h.score || 0), 1e-9)
  // One chip per file (best-ranked hit), in rank order.
  const seen = new Set<string>()
  const files = ranked.filter((h) => !seen.has(h.path) && seen.add(h.path))
  return (
    <section id="sec-retrieval" className="card section-anchor src-card" aria-labelledby="sec-retrieval-h">
      <header>
        <Icon name="file" size={16} />
        <h2 id="sec-retrieval-h">Evidence Sources</h2>
        {hits != null && (
          <span className="muted small">
            {hits} retrieval hit{hits === 1 ? '' : 's'} · {files.length} file{files.length === 1 ? '' : 's'}
          </span>
        )}
      </header>
      <div className="src-chips">
        {files.length > 0 ? (
          <>
            {files.slice(0, SHOWN).map((h) => (
              <span
                key={h.path}
                className="src-chip"
                title={`${h.path}:${h.start_line}-${h.end_line} · hybrid score ${h.score.toFixed(3)} (percentage is relative to the top hit)`}
              >
                <span className="mono">{base(h.path)}</span>
                <b>{Math.round(((h.score || 0) / max) * 100)}%</b>
              </span>
            ))}
            {files.length > SHOWN && !all && (
              <button type="button" className="src-chip more" onClick={() => setAll(true)}>
                +{files.length - SHOWN} more
              </button>
            )}
          </>
        ) : withPath.length > 0 ? (
          withPath.slice(0, 8).map((e) => (
            <span key={e.id} className="src-chip" title={`${e.kind} · ${e.id}`}>
              <span className="mono">
                {base(e.path!)}
                {e.line != null ? `:${e.line}` : ''}
              </span>
            </span>
          ))
        ) : (
          <span className="muted small">No retrieval hits or evidence locations recorded for this incident.</span>
        )}
        {files.length > 0 && (
          <button type="button" className="btn btn-sm btn-ghost src-toggle" aria-expanded={all} onClick={() => setAll((x) => !x)}>
            {all ? 'Hide ranking' : 'Why these?'}
          </button>
        )}
      </div>
      {all && (
        <div className="retrieved">
          <HitPath hits={ranked} snapshot={report.header.base_sha} />
        </div>
      )}
    </section>
  )
}
