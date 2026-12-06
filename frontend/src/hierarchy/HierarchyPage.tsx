import { useEffect, useMemo, useState } from 'react'
import { rankedHits } from '../incidents/HitPath'
import { useApi } from '../insights/data'
import type { PermissionRow } from '../review/PermissionPanel'
import { apiGet } from '../shared/api'
import type { AuditEvent, Report } from '../shared/types'
import { Empty, ErrorBox, Loading, PageHeader, Pill } from '../shared/ui'
import { HierarchyExplorer } from './HierarchyExplorer'
import { type HData, type Overlay, buildIndex, buildOverlay } from './model'

interface Saved {
  report: Report
  events: AuditEvent[]
  permissions: PermissionRow[]
}

/** Layered repository hierarchy page. With ?incident=<id> the saved investigation is drawn on top of it. */
export function HierarchyPage({ incident, node }: { incident: string | null; node: string | null }) {
  const { data, error, reload } = useApi<HData>('/insights/hierarchy')
  const [saved, setSaved] = useState<Saved | null>(null)
  const [savedError, setSavedError] = useState<string | null>(null)

  useEffect(() => {
    setSaved(null)
    setSavedError(null)
    if (!incident) return
    let live = true
    Promise.all([
      apiGet<Report>(`/incidents/${incident}/report`),
      apiGet<AuditEvent[]>(`/incidents/${incident}/events`).catch(() => [] as AuditEvent[]),
      apiGet<PermissionRow[]>(`/incidents/${incident}/permissions`).catch(() => [] as PermissionRow[]),
    ])
      .then(([report, events, permissions]) => live && setSaved({ report, events, permissions }))
      .catch((e) => live && setSavedError(e instanceof Error ? e.message : String(e)))
    return () => {
      live = false
    }
  }, [incident])

  const overlay = useMemo<Overlay | null>(() => {
    if (!data || !saved) return null
    const idx = buildIndex(data)
    const r = saved.report
    return buildOverlay(idx, {
      hits: rankedHits(saved.events),
      target: r.root_cause?.status === 'SUPPORTED' ? r.root_cause.target : null,
      patchPaths: r.patch?.paths ?? [],
      permissionFiles: saved.permissions.flatMap((p) => p.request.files),
      permissionKeys: saved.permissions.flatMap((p) => (p.request.config_key ? [p.request.config_key] : [])),
      verified: r.header.state === 'VERIFIED',
    })
  }, [data, saved])

  if (error) return <ErrorBox onRetry={reload}>Could not load the hierarchy snapshot: {error}</ErrorBox>
  if (!data) return <Loading label="Loading the repository hierarchy…" />
  if (data.nodes.length === 0) return <Empty title="No hierarchy available">The code graph snapshot has no nodes.</Empty>

  return (
    <>
      <PageHeader
        title="Repository hierarchy"
        sub={`${data.stats.by_layer.file ?? 0} files, ${data.stats.by_layer.class ?? 0} classes, ${data.stats.by_layer.function ?? 0} functions and ${data.stats.by_layer.variable ?? 0} variables or configuration keys, from the code graph of ${data.path_prefix}.`}
        badge={
          incident ? (
            <Pill tone="info" title="Marks come from this incident's saved report, audit events and permission requests. Nothing is recomputed and no model is called.">
              saved investigation {incident.slice(0, 8)}
            </Pill>
          ) : undefined
        }
        actions={incident ? <a className="btn" href={`#/incidents/${incident}`}>Back to the investigation</a> : undefined}
      />
      {incident && !saved && !savedError && <p className="muted">Loading the saved investigation…</p>}
      {savedError && <ErrorBox>Could not load incident {incident?.slice(0, 8)}: {savedError}. Showing the plain hierarchy.</ErrorBox>}
      <HierarchyExplorer key={incident ?? 'none'} data={data} overlay={overlay} initialNode={node} />
    </>
  )
}
