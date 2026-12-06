import { Dashboard } from './dashboard/Dashboard'
import { FactorialView } from './evaluation/FactorialView'
import { RunDetail } from './evaluation/RunDetail'
import { GuidedDemo } from './demo/GuidedDemo'
import { IncidentDetail } from './incidents/IncidentDetail'
import { IncidentList } from './incidents/IncidentList'
import { NewIncidentPage } from './incidents/NewIncident'
import { Shell } from './layout/Shell'
import { ErrorBoundary, NotFound } from './shared/ErrorBoundary'
import { HierarchyPage } from './hierarchy/HierarchyPage'
import { useRoute } from './shared/router'
import { ToastProvider } from './shared/toast'
import { ExperimentsPage } from './insights/ExperimentsPage'
import { DeploymentsPage, SettingsPage } from './system/Pages'
import { RepositoryPage } from './system/RepositoryPage'

export default function App() {
  const route = useRoute()
  const key = route.name + ('id' in route ? route.id : '') + ('caseId' in route ? (route.caseId ?? '') : '') + ('runs' in route ? route.runs.join(',') : '')
  return (
    <ToastProvider>
    <Shell>
      <ErrorBoundary resetKey={key}>
        {route.name === 'dashboard' && <Dashboard />}
        {route.name === 'list' && <IncidentList key={window.location.hash} />}
        {route.name === 'new' && <NewIncidentPage />}
        {route.name === 'detail' && <IncidentDetail key={route.id} id={route.id} />}
        {route.name === 'eval-list' && <ExperimentsPage />}
        {route.name === 'eval-detail' && <RunDetail key={route.id} id={route.id} />}
        {route.name === 'eval-compare' && <FactorialView runIds={route.runs} />}
        {route.name === 'repository' && <RepositoryPage />}
        {route.name === 'hierarchy' && <HierarchyPage incident={route.incident} node={route.node} />}
        {route.name === 'deployments' && <DeploymentsPage />}
        {route.name === 'settings' && <SettingsPage />}
        {route.name === 'demo' && <GuidedDemo caseId={route.caseId} step={route.step} />}
        {route.name === 'not-found' && <NotFound />}
      </ErrorBoundary>
    </Shell>
    </ToastProvider>
  )
}
