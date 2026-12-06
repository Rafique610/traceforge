import { useEffect, useState } from 'react'

export type Route =
  | { name: 'dashboard' }
  | { name: 'list' }
  | { name: 'new' }
  | { name: 'detail'; id: string }
  | { name: 'eval-list' }
  | { name: 'eval-detail'; id: string }
  | { name: 'eval-compare'; runs: string[] }
  | { name: 'repository' }
  | { name: 'hierarchy'; incident: string | null; node: string | null }
  | { name: 'deployments' }
  | { name: 'settings' }
  | { name: 'demo'; caseId: string | null; step: number }
  | { name: 'not-found' }

export function parseHash(hash: string): Route {
  const path = hash.replace(/^#/, '').replace(/[?].*$/, '') || '/'
  if (path === '/') return { name: 'dashboard' }
  if (path === '/incidents') return { name: 'list' }
  if (path === '/incidents/new') return { name: 'new' }
  if (path === '/evaluation') return { name: 'eval-list' }
  if (path === '/repository') return { name: 'repository' }
  if (path === '/hierarchy') {
    const q = new URLSearchParams(hash.split('?')[1] ?? '')
    return { name: 'hierarchy', incident: q.get('incident'), node: q.get('node') }
  }
  if (path === '/deployments') return { name: 'deployments' }
  if (path === '/settings') return { name: 'settings' }
  const d = /^\/demo(?:\/([^/]+))?$/.exec(path)
  if (d) {
    const step = Number(new URLSearchParams(hash.split('?')[1] ?? '').get('step') ?? 0)
    return { name: 'demo', caseId: d[1] ? decodeURIComponent(d[1]) : null, step: Number.isFinite(step) ? step : 0 }
  }
  if (path === '/evaluation/compare') {
    const q = new URLSearchParams(hash.split('?')[1] ?? '')
    return { name: 'eval-compare', runs: (q.get('runs') ?? '').split(',').filter(Boolean) }
  }
  const e = /^\/evaluation\/([^/]+)$/.exec(path)
  if (e) return { name: 'eval-detail', id: decodeURIComponent(e[1]) }
  const m = /^\/incidents\/([^/]+)$/.exec(path)
  if (m) return { name: 'detail', id: decodeURIComponent(m[1]) }
  return { name: 'not-found' }
}

export function useRoute(): Route {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const on = () => setHash(window.location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return parseHash(hash)
}

export const runHref = (id: string) => `#/evaluation/${encodeURIComponent(id)}`
export const incidentHref = (id: string) => `#/incidents/${encodeURIComponent(id)}`
