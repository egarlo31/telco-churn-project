import { useCallback, useMemo, useState } from 'react'
import type { AppPage, Credentials } from './types'
import { createApi } from './lib/api'
import { Layout } from './components/Layout'
import { LoginPage } from './components/LoginPage'
import { DashboardPage } from './pages/DashboardPage'
import { CustomersPage } from './pages/CustomersPage'
import { PredictPage } from './pages/PredictPage'
import { ModelInfoPage } from './pages/ModelInfoPage'

export default function App() {
  const [credentials, setCredentials] = useState<Credentials | null>(null)
  const [page, setPage] = useState<AppPage>('dashboard')
  const [predictCustomerId, setPredictCustomerId] = useState<string | null>(null)
  const [predictionDirty, setPredictionDirty] = useState(false)

  const api = useMemo(
    () => (credentials ? createApi(credentials) : null),
    [credentials],
  )

  const logout = useCallback(() => {
    setCredentials(null)
    setPage('dashboard')
    setPredictCustomerId(null)
    setPredictionDirty(false)
  }, [])

  const handleLogin = useCallback((next: Credentials) => {
    setCredentials(next)
    setPage('dashboard')
  }, [])

  const navigate = useCallback(
    (next: AppPage) => {
      if (page === 'predict' && next !== 'predict' && predictionDirty) {
        if (!window.confirm('You have unsaved changes in the prediction form. Discard them?')) {
          return
        }
      }
      setPredictionDirty(false)
      // Sidebar navigation always opens a fresh prediction page.
      if (next === 'predict') setPredictCustomerId(null)
      setPage(next)
    },
    [page, predictionDirty],
  )

  const openPrediction = useCallback((customerId: string) => {
    setPredictCustomerId(customerId)
    setPage('predict')
  }, [])

  if (!credentials || !api) {
    return <LoginPage onLogin={handleLogin} />
  }

  return (
    <Layout
      page={page}
      username={credentials.username}
      onNavigate={navigate}
      onLogout={logout}
    >
      {page === 'dashboard' && <DashboardPage api={api} onUnauthorized={logout} />}
      {page === 'customers' && (
        <CustomersPage api={api} onUnauthorized={logout} onPredict={openPrediction} />
      )}
      {page === 'predict' && (
        <PredictPage
          key={predictCustomerId ?? 'manual'}
          api={api}
          onUnauthorized={logout}
          initialCustomerId={predictCustomerId ?? undefined}
          onDirtyChange={setPredictionDirty}
        />
      )}
      {page === 'model' && <ModelInfoPage />}
    </Layout>
  )
}
