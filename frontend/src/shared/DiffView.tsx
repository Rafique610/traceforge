import { useMemo, useState } from 'react'
import { langOf, tokenize, type Lang } from './highlight'

export type Kind = 'add' | 'del' | 'hunk' | 'meta' | 'ctx'

export interface DiffLine {
  kind: Kind
  text: string
  oldNo: number | null
  newNo: number | null
}
export interface DiffFile {
  path: string
  add: number
  del: number
  lines: DiffLine[]
}

function classifyLine(line: string): Kind {
  if (line.startsWith('+++') || line.startsWith('---') || line.startsWith('diff ') || line.startsWith('index '))
    return 'meta'
  if (line.startsWith('\\')) return 'meta'
  if (line.startsWith('@@')) return 'hunk'
  if (line.startsWith('+')) return 'add'
  if (line.startsWith('-')) return 'del'
  return 'ctx'
}

/** Parse a unified diff into files with per-line numbers. Pure: it only re-shapes the API's diff text. */
export function parseDiff(diff: string): DiffFile[] {
  const files: DiffFile[] = []
  let cur: DiffFile | null = null
  let o = 0
  let n = 0
  const start = (path: string): DiffFile => {
    const f: DiffFile = { path, add: 0, del: 0, lines: [] }
    files.push(f)
    cur = f
    return f
  }
  for (const raw of diff.replace(/\n$/, '').split('\n')) {
    const kind = classifyLine(raw)
    if (kind === 'meta' && raw.startsWith('diff --git')) {
      const m = / b\/(.+)$/.exec(raw)
      start(m ? m[1] : raw).lines.push({ kind, text: raw, oldNo: null, newNo: null })
      continue
    }
    const open = cur as DiffFile | null
    // A new "--- " header after hunk content (and without a preceding "diff --git") starts the next file.
    if (kind === 'meta' && raw.startsWith('--- ') && (!open || open.lines.some((l) => l.kind !== 'meta'))) {
      start(raw.slice(4).replace(/^a\//, ''))
    }
    const f = (cur as DiffFile | null) ?? start('(patch)')
    if (kind === 'meta' && raw.startsWith('+++ ')) {
      const p = raw.slice(4).replace(/^b\//, '')
      if (p !== '/dev/null') f.path = p
    }
    if (kind === 'hunk') {
      const m = /^@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(raw)
      o = m ? Number(m[1]) : 0
      n = m ? Number(m[2]) : 0
      f.lines.push({ kind, text: raw, oldNo: null, newNo: null })
    } else if (kind === 'add') {
      f.add++
      f.lines.push({ kind, text: raw.slice(1), oldNo: null, newNo: n++ })
    } else if (kind === 'del') {
      f.del++
      f.lines.push({ kind, text: raw.slice(1), oldNo: o++, newNo: null })
    } else if (kind === 'ctx') {
      f.lines.push({ kind, text: raw.slice(1), oldNo: o++, newNo: n++ })
    } else {
      f.lines.push({ kind, text: raw, oldNo: null, newNo: null })
    }
  }
  return files
}

export function Highlighted({ text, lang }: { text: string; lang: Lang }) {
  const toks = tokenize(text, lang)
  if (toks.length === 0) return <> </>
  return (
    <>
      {toks.map((t, i) =>
        t.cls ? (
          <span key={i} className={`tk-${t.cls}`}>
            {t.text}
          </span>
        ) : (
          t.text
        ),
      )}
    </>
  )
}

const SIGN: Record<Kind, string> = { add: '+', del: '-', ctx: ' ', hunk: '', meta: '' }

function UnifiedFile({ file }: { file: DiffFile }) {
  const lang = langOf(file.path)
  return (
    <>
      {file.lines.map((l, i) => (
        <div key={i} className={`diff-line diff-${l.kind}`} data-kind={l.kind}>
          {l.kind === 'hunk' || l.kind === 'meta' ? (
            <span className="tx">{l.text || ' '}</span>
          ) : (
            <>
              <span className="ln">{l.oldNo ?? ''}</span>
              <span className="ln">{l.newNo ?? ''}</span>
              <span className="tx" data-sign={SIGN[l.kind]}>
                <Highlighted text={l.text} lang={lang} />
              </span>
            </>
          )}
        </div>
      ))}
    </>
  )
}

interface Pair {
  l?: DiffLine
  r?: DiffLine
  full?: DiffLine
}
function pairLines(lines: DiffLine[]): Pair[] {
  const out: Pair[] = []
  let i = 0
  while (i < lines.length) {
    const l = lines[i]
    if (l.kind === 'hunk' || l.kind === 'meta') {
      out.push({ full: l })
      i++
    } else if (l.kind === 'ctx') {
      out.push({ l, r: l })
      i++
    } else {
      const dels: DiffLine[] = []
      const adds: DiffLine[] = []
      while (i < lines.length && lines[i].kind === 'del') dels.push(lines[i++])
      while (i < lines.length && lines[i].kind === 'add') adds.push(lines[i++])
      for (let k = 0; k < Math.max(dels.length, adds.length); k++) out.push({ l: dels[k], r: adds[k] })
    }
  }
  return out
}

function SplitFile({ file }: { file: DiffFile }) {
  const lang = langOf(file.path)
  const half = (line: DiffLine | undefined, side: 'l' | 'r') => {
    if (!line) return <div className="half empty-cell" />
    const no = side === 'l' ? line.oldNo : line.newNo
    return (
      <div className={`half ${line.kind === 'add' ? 'diff-add' : line.kind === 'del' ? 'diff-del' : ''}`}>
        <span className="ln">{no ?? ''}</span>
        <span className="tx">
          <Highlighted text={line.text} lang={lang} />
        </span>
      </div>
    )
  }
  return (
    <div className="diff-split">
      {pairLines(file.lines).map((p, i) =>
        p.full ? (
          <div key={i} className={`span-all diff-line diff-${p.full.kind}`} data-kind={p.full.kind}>
            <span className="tx">{p.full.text}</span>
          </div>
        ) : (
          <div key={i} style={{ display: 'contents' }}>
            {half(p.l, 'l')}
            {half(p.r, 'r')}
          </div>
        ),
      )}
    </div>
  )
}

export function DiffView({ diff }: { diff: string }) {
  const [mode, setMode] = useState<'unified' | 'split'>('unified')
  const [collapsed, setCollapsed] = useState<Record<number, boolean>>({})
  const [current, setCurrent] = useState(0)
  const files = useMemo(() => parseDiff(diff), [diff])
  if (!diff.trim()) return <p className="muted" style={{ padding: 16 }}>The patch diff is empty.</p>
  const shown = files.filter((f) => f.lines.some((l) => l.kind !== 'meta'))
  const list = shown.length > 0 ? shown : files

  function jump(i: number) {
    const n = (i + list.length) % list.length
    setCurrent(n)
    setCollapsed((c) => ({ ...c, [n]: false }))
    document.getElementById(`diff-file-${n}`)?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
  }
  const allCollapsed = list.every((_, i) => collapsed[i])

  return (
    <div className="diffview">
      <div className="diff-toolbar">
        <span className="grow muted">
          {list.length} file{list.length === 1 ? '' : 's'} changed ·{' '}
          <span className="plus">+{list.reduce((a, f) => a + f.add, 0)}</span>{' '}
          <span className="minus">−{list.reduce((a, f) => a + f.del, 0)}</span>
        </span>
        {list.length > 1 && (
          <div className="seg" role="group" aria-label="Jump between files">
            <button type="button" onClick={() => jump(current - 1)} aria-label="Previous file">
              ‹ Prev
            </button>
            <button type="button" onClick={() => jump(current + 1)} aria-label="Next file">
              Next ›
            </button>
          </div>
        )}
        <button
          type="button"
          className="btn btn-sm btn-ghost"
          onClick={() => setCollapsed(allCollapsed ? {} : Object.fromEntries(list.map((_, i) => [i, true])))}
        >
          {allCollapsed ? 'Expand all' : 'Collapse all'}
        </button>
        <div className="seg" role="group" aria-label="Diff layout">
          <button type="button" aria-pressed={mode === 'unified'} onClick={() => setMode('unified')}>
            Unified
          </button>
          <button type="button" aria-pressed={mode === 'split'} onClick={() => setMode('split')}>
            Split
          </button>
        </div>
      </div>
      <ul className="file-tabs" aria-label="Affected files">
        {list.map((f, i) => (
          <li key={i}>
            <button type="button" className="file-tab" aria-current={i === current ? 'true' : undefined} onClick={() => jump(i)}>
              <span className="path">{f.path}</span>
              <span className="plus">+{f.add}</span>
              <span className="minus">−{f.del}</span>
              <DiffBar add={f.add} del={f.del} />
            </button>
          </li>
        ))}
      </ul>
      <div className="diff" role="region" aria-label={mode === 'unified' ? 'Unified diff' : 'Split diff'} tabIndex={0}>
        {list.map((f, i) => (
          <div key={i} id={`diff-file-${i}`} className="diff-file" data-path={f.path}>
            <div className="diff-file-head">
              <button
                type="button"
                className="collapse-btn"
                aria-expanded={!collapsed[i]}
                aria-label={`${collapsed[i] ? 'Expand' : 'Collapse'} ${f.path}`}
                onClick={() => setCollapsed((c) => ({ ...c, [i]: !c[i] }))}
              >
                {collapsed[i] ? '▸' : '▾'}
              </button>
              <span className="grow">{f.path}</span>
              <span className="plus">+{f.add}</span>
              <span className="minus">−{f.del}</span>
            </div>
            {!collapsed[i] && (mode === 'unified' ? <UnifiedFile file={f} /> : <SplitFile file={f} />)}
          </div>
        ))}
      </div>
    </div>
  )
}

/** Five-block change bar like a code host: green share for additions, red for deletions. */
function DiffBar({ add, del }: { add: number; del: number }) {
  const total = add + del
  const g = total ? Math.round((add / total) * 5) : 0
  const r = total ? 5 - g : 0
  return (
    <span className="dbar" aria-hidden="true">
      {Array.from({ length: 5 }, (_, i) => (
        <i key={i} className={i < g ? 'a' : i < g + r ? 'd' : ''} />
      ))}
    </span>
  )
}
