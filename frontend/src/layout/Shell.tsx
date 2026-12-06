import { useEffect, useState, type ReactNode } from 'react'
import { HealthBadge, useHealth } from '../health/HealthBadge'
import { useRoute, type Route } from '../shared/router'
import { ThemeToggle } from '../shared/theme'
import { Icon, LogoMark, type IconName } from '../shared/ui'
import { GlobalSearch, Notifications, ProfileMenu } from './TopbarWidgets'

interface NavItem {
  href: string
  label: string
  icon: IconName
  active: (r: Route) => boolean
}

const GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Workspace',
    items: [
      { href: '#/', label: 'Dashboard', icon: 'home', active: (r) => r.name === 'dashboard' },
      { href: '#/incidents/new', label: 'New Investigation', icon: 'play', active: (r) => r.name === 'new' },
      { href: '#/incidents', label: 'Investigations', icon: 'history', active: (r) => r.name === 'list' || r.name === 'detail' },
      { href: '#/demo', label: 'Guided Demo', icon: 'target', active: (r) => r.name === 'demo' },
    ],
  },
  {
    label: 'Platform',
    items: [
      { href: '#/repository', label: 'Repository', icon: 'database', active: (r) => r.name === 'repository' },
      { href: '#/hierarchy', label: 'Hierarchy', icon: 'layers', active: (r) => r.name === 'hierarchy' },
      {
        href: '#/evaluation',
        label: 'Experiments & Analytics',
        icon: 'chart',
        active: (r) => r.name === 'eval-list' || r.name === 'eval-detail' || r.name === 'eval-compare',
      },
      { href: '#/deployments', label: 'Deployments & System', icon: 'cloud', active: (r) => r.name === 'deployments' },
      { href: '#/settings', label: 'Settings', icon: 'settings', active: (r) => r.name === 'settings' },
    ],
  },
]

export function breadcrumbs(r: Route): { label: string; href?: string }[] {
  const home = { label: 'TraceForge', href: '#/' }
  switch (r.name) {
    case 'dashboard':
      return [home, { label: 'Dashboard' }]
    case 'list':
      return [home, { label: 'Investigations' }]
    case 'new':
      return [home, { label: 'Investigations', href: '#/incidents' }, { label: 'New investigation' }]
    case 'detail':
      return [home, { label: 'Investigations', href: '#/incidents' }, { label: r.id.slice(0, 8) }]
    case 'eval-list':
      return [home, { label: 'Experiments & Analytics' }]
    case 'eval-compare':
      return [home, { label: 'Experiments & Analytics', href: '#/evaluation' }, { label: 'Compare conditions' }]
    case 'eval-detail':
      return [home, { label: 'Experiments & Analytics', href: '#/evaluation' }, { label: r.id }]
    case 'repository':
      return [home, { label: 'Repository' }]
    case 'hierarchy':
      return r.incident
        ? [home, { label: 'Investigations', href: '#/incidents' }, { label: r.incident.slice(0, 8), href: `#/incidents/${r.incident}` }, { label: 'Hierarchy' }]
        : [home, { label: 'Hierarchy' }]
    case 'deployments':
      return [home, { label: 'Deployments & System' }]
    case 'demo':
      return r.caseId ? [home, { label: 'Guided Demo', href: '#/demo' }, { label: r.caseId }] : [home, { label: 'Guided Demo' }]
    case 'settings':
      return [home, { label: 'Settings' }]
    default:
      return [home, { label: 'Not found' }]
  }
}

export function Shell({ children }: { children: ReactNode }) {
  const route = useRoute()
  const [open, setOpen] = useState(false)

  // Close the drawer on navigation and on Escape.
  const routeKey = JSON.stringify(route)
  useEffect(() => setOpen(false), [routeKey])
  useEffect(() => {
    if (!open) return
    const on = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [open])

  const crumbs = breadcrumbs(route)
  return (
    <div className="shell">
      <aside className="sidebar" id="app-sidebar" data-open={open} aria-label="Primary">
        <a className="brand" href="#/" aria-label="TraceForge home">
          <LogoMark size={30} />
          <span className="brand-text">
            <span>TraceForge</span>
            <small>Autonomous Code Repair</small>
          </span>
        </a>
        <nav aria-label="Main navigation">
          {GROUPS.map((g) => (
            <div className="nav-group" key={g.label}>
              <div className="nav-label">{g.label}</div>
              {g.items.map((i) => (
                <a key={i.href} className="nav-link" href={i.href} aria-current={i.active(route) ? 'page' : undefined}>
                  <Icon name={i.icon} />
                  {i.label}
                </a>
              ))}
            </div>
          ))}
        </nav>
        <SystemCard />
      </aside>
      <div className="scrim" data-open={open} onClick={() => setOpen(false)} aria-hidden="true" />
      <div className="main-col">
        <header className="topbar">
          <button
            type="button"
            className="btn btn-ghost icon-btn menu-btn"
            aria-label={open ? 'Close navigation' : 'Open navigation'}
            aria-expanded={open}
            aria-controls="app-sidebar"
            onClick={() => setOpen((v) => !v)}
          >
            <Icon name={open ? 'close' : 'menu'} />
          </button>
          <div className="repo-ctx" title="Indexed target: the lab services repository on its main branch">
            <Icon name="repo" size={14} />
            <span>lab services</span>
            <span className="sep">·</span>
            <Icon name="branch" size={14} />
            <span className="mono">main</span>
          </div>
          <nav className="crumbs" aria-label="Breadcrumb">
            <ol>
              {crumbs.map((c, i) => (
                <li key={i} aria-current={i === crumbs.length - 1 ? 'page' : undefined}>
                  {c.href ? <a href={c.href}>{c.label}</a> : c.label}
                </li>
              ))}
            </ol>
          </nav>
          <GlobalSearch />
          <HealthBadge />
          <Notifications />
          <ThemeToggle />
          <ProfileMenu />
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  )
}

/** Sidebar status card: the real /health result and backend version. */
function SystemCard() {
  const { state, health } = useHealth(30000)
  const label = state === 'ok' ? 'System Online' : state === 'loading' ? 'Checking system…' : state === 'degraded' ? 'System degraded' : 'API unreachable'
  return (
    <div className="side-foot sys-card" data-state={state} role="status">
      <span className="sys-dot" aria-hidden="true" />
      <span>
        <strong>{label}</strong>
        <small>{health ? `v${health.version}` : 'Nothing is deployed automatically'}</small>
      </span>
    </div>
  )
}
