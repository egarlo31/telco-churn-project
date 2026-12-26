import { useEffect, useState } from 'react'
import type { Api } from '../lib/api'
import { ApiError } from '../lib/api'
import { loadModelInfo } from '../lib/modelInfo'
import type { ModelInfo } from '../types'
import { Badge, Card, ErrorBanner, Spinner } from '../components/ui'
import { formatPercent } from '../lib/format'

interface DashboardPageProps {
  api: Api
  onUnauthorized: () => void
}

export function DashboardPage({ api, onUnauthorized }: DashboardPageProps) {
  const [health, setHealth] = useState<'loading' | 'ok' | 'error'>('loading')
  const [healthMessage, setHealthMessage] = useState('')
  const [customerCount, setCustomerCount] = useState<number | null>(null)
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null)
  const [customersError, setCustomersError] = useState<string | null>(null)
  const [modelError, setModelError] = useState<string | null>(null)

  useEffect(() => {
    let active = true

    // Independent requests: each card fills as soon as its own data arrives.
    async function loadHealth() {
      try {
        const value = await api.health()
        if (active) {
          setHealth('ok')
          setHealthMessage(value)
        }
      } catch {
        if (active) setHealth('error')
      }
    }

    async function loadCustomerCount() {
      try {
        const page = await api.listCustomers(0, 1)
        if (active) setCustomerCount(page.totalElements)
      } catch (caught) {
        if (!active) return
        if (caught instanceof ApiError && caught.status === 401) {
          onUnauthorized()
          return
        }
        setCustomersError(caught instanceof Error ? caught.message : 'Could not load customers.')
      }
    }

    async function loadModel() {
      try {
        const info = await loadModelInfo()
        if (active) setModelInfo(info)
      } catch (caught) {
        if (active) {
          setModelError(
            caught instanceof Error ? caught.message : 'Could not load model information.',
          )
        }
      }
    }

    void loadHealth()
    void loadCustomerCount()
    void loadModel()
    return () => {
      active = false
    }
  }, [api, onUnauthorized])

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Dashboard</h1>
        <p className="mt-1 text-sm text-slate-500">
          Live status of the churn platform and the served model.
        </p>
      </header>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <Card title="System health" subtitle="Spring Boot /api/health">
          {health === 'loading' && <Spinner />}
          {health === 'ok' && (
            <div className="flex items-center gap-3">
              <Badge tone="success">Operational</Badge>
              <span className="text-sm text-slate-400">{healthMessage}</span>
            </div>
          )}
          {health === 'error' && <Badge tone="danger">Unavailable</Badge>}
        </Card>

        <Card title="Customers" subtitle="Rows in the customers table">
          {customersError ? (
            <ErrorBanner message={customersError} />
          ) : customerCount === null ? (
            <Spinner />
          ) : (
            <p className="text-3xl font-semibold tabular-nums text-slate-50">{customerCount}</p>
          )}
        </Card>

        <Card title="Served model" subtitle="Artifact-backed configuration">
          {modelError ? (
            <ErrorBanner message={modelError} />
          ) : modelInfo === null ? (
            <Spinner />
          ) : (
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500">Calibration</dt>
                <dd className="font-medium text-slate-200">
                  {modelInfo.threshold.calibration_method}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500">Decision threshold</dt>
                <dd className="font-medium tabular-nums text-slate-200">
                  {formatPercent(modelInfo.threshold.decision_threshold)}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500">Test ROC-AUC</dt>
                <dd className="font-medium tabular-nums text-slate-200">
                  {modelInfo.metrics.calibrated.roc_auc.toFixed(3)}
                </dd>
              </div>
            </dl>
          )}
        </Card>
      </div>

      <Card title="How this demo fits together" subtitle="Browser → Nginx/React → Spring Boot → FastAPI/PostgreSQL">
        <ul className="grid gap-2 text-sm text-slate-400 sm:grid-cols-2">
          <li>Customer records and prediction history live in PostgreSQL.</li>
          <li>Spring Boot validates requests and orchestrates the workflow.</li>
          <li>FastAPI runs the serialized calibrated LightGBM pipeline.</li>
          <li>This UI never computes a prediction locally.</li>
        </ul>
      </Card>
    </div>
  )
}
