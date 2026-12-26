import { useCallback, useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import type { Api } from '../lib/api'
import { ApiError } from '../lib/api'
import type { Customer, PredictionResponse } from '../types'
import { customerSchema, emptyCustomer } from '../schemas/customer'
import type { CustomerFormValues } from '../schemas/customer'
import { toFormValues } from '../lib/customerForm'
import { CustomerFields } from '../components/CustomerFields'
import { ProbabilityGauge } from '../components/ProbabilityGauge'
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PrimaryButton,
  SecondaryButton,
  Spinner,
} from '../components/ui'
import { inputClass } from '../lib/uiStyles'
import { formatDate, formatPercent } from '../lib/format'

type Mode = 'existing' | 'new'
type BusyAction = 'predict' | 'save' | 'create' | null

interface PredictPageProps {
  api: Api
  onUnauthorized: () => void
  initialCustomerId?: string
  onDirtyChange?: (dirty: boolean) => void
}

export function PredictPage({
  api,
  onUnauthorized,
  initialCustomerId,
  onDirtyChange,
}: PredictPageProps) {
  const [mode, setMode] = useState<Mode>('existing')
  const [searchId, setSearchId] = useState(initialCustomerId ?? '')
  const [loadedCustomer, setLoadedCustomer] = useState<Customer | null>(null)
  const [loadingCustomer, setLoadingCustomer] = useState(false)
  const [searchError, setSearchError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [busyAction, setBusyAction] = useState<BusyAction>(null)
  const [result, setResult] = useState<PredictionResponse | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    setError,
    getValues,
    setValue,
    formState: { errors, isDirty },
  } = useForm<CustomerFormValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: emptyCustomer,
  })

  // Notify the shell so it can warn before SPA navigation.
  useEffect(() => {
    onDirtyChange?.(isDirty)
  }, [isDirty, onDirtyChange])
  useEffect(() => () => onDirtyChange?.(false), [onDirtyChange])

  // Browser-level warning for reloads and tab closes.
  useEffect(() => {
    if (!isDirty) return
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [isDirty])

  const confirmDiscard = useCallback(
    () => !isDirty || window.confirm('You have unsaved changes. Discard them?'),
    [isDirty],
  )

  const handleApiError = useCallback(
    (caught: unknown) => {
      if (caught instanceof ApiError) {
        if (caught.status === 401) {
          onUnauthorized()
          setActionError('Session expired. Please sign in again.')
          return
        }
        if (caught.fieldErrors) {
          for (const [field, message] of Object.entries(caught.fieldErrors)) {
            if (field in emptyCustomer) {
              setError(field as keyof CustomerFormValues, { type: 'server', message })
            }
          }
        }
        if (caught.status === 502 || caught.status === 504) {
          setActionError(
            `The inference service could not complete the request (HTTP ${caught.status}): ${caught.message}`,
          )
        } else {
          setActionError(caught.message)
        }
        return
      }
      setActionError(caught instanceof Error ? caught.message : 'Unexpected error.')
    },
    [onUnauthorized, setError],
  )

  const loadCustomer = useCallback(
    async (customerId: string) => {
      const id = customerId.trim()
      if (!id) {
        setSearchError('Enter a customer ID.')
        return
      }
      setLoadingCustomer(true)
      setSearchError(null)
      setActionError(null)
      setActionMessage(null)
      try {
        const customer = await api.getCustomer(id)
        setLoadedCustomer(customer)
        setSearchId(customer.customerId)
        reset(toFormValues(customer))
        setResult(null)
      } catch (caught) {
        setLoadedCustomer(null)
        reset(emptyCustomer)
        setResult(null)
        if (caught instanceof ApiError) {
          if (caught.status === 401) {
            onUnauthorized()
            return
          }
          if (caught.status === 404) {
            setSearchError(
              `No customer found with ID "${id}". Switch to "New customer" to create it.`,
            )
            return
          }
        }
        setSearchError(caught instanceof Error ? caught.message : 'Unexpected error.')
      } finally {
        setLoadingCustomer(false)
      }
    },
    [api, onUnauthorized, reset],
  )

  // Preload when arriving from the Customers table.
  const initialLoadDone = useRef(false)
  useEffect(() => {
    if (!initialCustomerId || initialLoadDone.current) return
    initialLoadDone.current = true
    setMode('existing')
    setSearchId(initialCustomerId)
    void loadCustomer(initialCustomerId)
  }, [initialCustomerId, loadCustomer])

  function switchMode(next: Mode) {
    if (next === mode) return
    if (!confirmDiscard()) return
    setMode(next)
    setSearchError(null)
    setActionError(null)
    setActionMessage(null)
    setResult(null)
    if (next === 'existing' && loadedCustomer) {
      reset(toFormValues(loadedCustomer))
    } else {
      setLoadedCustomer(null)
      reset(emptyCustomer)
    }
  }

  function handleLoad() {
    if (!confirmDiscard()) return
    void loadCustomer(searchId)
  }

  function handleDiscard() {
    reset(loadedCustomer ? toFormValues(loadedCustomer) : emptyCustomer)
    setActionError(null)
  }

  async function handlePredict() {
    if (!loadedCustomer) return
    if (isDirty) {
      setActionError(
        'Save or discard your changes before predicting: the prediction uses the stored customer data.',
      )
      return
    }
    setBusyAction('predict')
    setActionError(null)
    setActionMessage(null)
    setResult(null)
    try {
      setResult(await api.predict(loadedCustomer.customerId))
    } catch (caught) {
      handleApiError(caught)
    } finally {
      setBusyAction(null)
    }
  }

  const handleSave = handleSubmit(async (values) => {
    if (!loadedCustomer) return
    setBusyAction('save')
    setActionError(null)
    setActionMessage(null)
    try {
      const updated = await api.updateCustomer(loadedCustomer.customerId, {
        ...values,
        churn: loadedCustomer.churn,
      })
      setLoadedCustomer(updated)
      reset(toFormValues(updated))
      setActionMessage('Customer changes saved.')
    } catch (caught) {
      handleApiError(caught)
    } finally {
      setBusyAction(null)
    }
  })

  const handleCreate = handleSubmit(async (values) => {
    setBusyAction('create')
    setActionError(null)
    setActionMessage(null)
    try {
      const created = await api.createCustomer({ ...values, churn: null })
      setLoadedCustomer(created)
      setSearchId(created.customerId)
      setMode('existing')
      reset(toFormValues(created))
      setActionMessage(
        `Customer ${created.customerId} created. You can now request a prediction.`,
      )
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        setActionError(
          `Customer "${values.customerId}" already exists. Switch to "Existing customer" to load it.`,
        )
      } else {
        handleApiError(caught)
      }
    } finally {
      setBusyAction(null)
    }
  })

  const busy = busyAction !== null

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Churn prediction</h1>
        <p className="mt-1 text-sm text-slate-500">
          Load an existing customer or create a new one, then request a real prediction
          from the ML service.
        </p>
      </header>

      <div
        role="tablist"
        aria-label="Customer mode"
        className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'existing'}
          onClick={() => switchMode('existing')}
          className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
            mode === 'existing' ? 'bg-cyan-500/15 text-cyan-300' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Existing customer
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'new'}
          onClick={() => switchMode('new')}
          className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
            mode === 'new' ? 'bg-cyan-500/15 text-cyan-300' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          New customer
        </button>
      </div>

      {actionError && <ErrorBanner message={actionError} />}
      {actionMessage && (
        <div role="status" className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          {actionMessage}
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <Card
          title={mode === 'existing' ? 'Existing customer' : 'New customer'}
          subtitle={
            mode === 'existing'
              ? 'Search by customer ID to load the stored attributes.'
              : 'Creating a customer writes to the database; prediction is available afterwards.'
          }
        >
          {mode === 'existing' && (
            <div className="mb-5 space-y-3">
              <label
                htmlFor="customer-search"
                className="block text-xs font-medium uppercase tracking-wide text-slate-400"
              >
                Search customer ID
              </label>
              <div className="flex flex-wrap gap-2">
                <input
                  id="customer-search"
                  value={searchId}
                  onChange={(event) => setSearchId(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault()
                      handleLoad()
                    }
                  }}
                  placeholder="e.g. 7590-VHVEG"
                  className={`${inputClass()} max-w-sm`}
                />
                <SecondaryButton type="button" onClick={handleLoad} disabled={loadingCustomer}>
                  Load customer
                </SecondaryButton>
              </div>
              {searchError && <ErrorBanner message={searchError} />}
              {loadingCustomer && <Spinner label="Loading customer…" />}
            </div>
          )}

          {mode === 'existing' && !loadedCustomer && !loadingCustomer && (
            <EmptyState
              title="No customer loaded"
              description="Search an existing customer ID, or switch to New customer."
            />
          )}

          {(mode === 'new' || loadedCustomer) && (
            <form
              className="space-y-6"
              onSubmit={mode === 'existing' ? handleSave : handleCreate}
              noValidate
            >
              {loadedCustomer && mode === 'existing' && (
                <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/40 px-3 py-2 text-sm">
                  <Badge tone="info">Loaded</Badge>
                  <span className="font-medium text-slate-100">{loadedCustomer.customerId}</span>
                  <span className="text-slate-500">
                    {loadedCustomer.contract} · tenure {loadedCustomer.tenure}
                  </span>
                </div>
              )}

              <CustomerFields
                register={register}
                errors={errors}
                getValues={getValues}
                setValue={setValue}
                lockCustomerId={mode === 'existing'}
              />

              {isDirty && (
                <p role="status" className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                  Unsaved changes. Save or discard them before predicting.
                </p>
              )}

              <div className="flex flex-wrap gap-3 border-t border-slate-800 pt-4">
                {mode === 'existing' ? (
                  <>
                    <PrimaryButton
                      type="button"
                      onClick={() => void handlePredict()}
                      loading={busyAction === 'predict'}
                      disabled={!loadedCustomer || isDirty || busy}
                    >
                      Predict
                    </PrimaryButton>
                    <SecondaryButton type="submit" disabled={!isDirty || busy}>
                      {busyAction === 'save' ? 'Saving…' : 'Save changes'}
                    </SecondaryButton>
                    <SecondaryButton type="button" onClick={handleDiscard} disabled={!isDirty || busy}>
                      Discard changes
                    </SecondaryButton>
                  </>
                ) : (
                  <>
                    <PrimaryButton type="submit" loading={busyAction === 'create'} disabled={busy}>
                      Create customer
                    </PrimaryButton>
                    <SecondaryButton
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        if (confirmDiscard()) reset(emptyCustomer)
                      }}
                    >
                      Reset
                    </SecondaryButton>
                  </>
                )}
              </div>
            </form>
          )}
        </Card>

        <div className="space-y-4">
          <Card title="Prediction result" subtitle="Returned by /api/predictions">
            {result === null ? (
              <EmptyState
                title="No prediction yet"
                description="Load or create a customer, then request a prediction."
              />
            ) : (
              <div data-testid="prediction-result" className="space-y-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs uppercase tracking-wide text-slate-400">
                    Predicted class
                  </span>
                  <Badge tone={result.churnPrediction ? 'danger' : 'success'}>
                    {result.churnPrediction ? 'Likely to churn' : 'Likely to stay'}
                  </Badge>
                </div>

                <ProbabilityGauge
                  probability={result.churnProbability}
                  threshold={result.decisionThreshold}
                />

                <dl className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-slate-500">Threshold</dt>
                    <dd className="tabular-nums text-slate-200">
                      {formatPercent(result.decisionThreshold)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-slate-500">Request ID</dt>
                    <dd data-testid="prediction-request-id" className="tabular-nums text-slate-200">
                      {result.requestId}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-slate-500">Prediction ID</dt>
                    <dd className="tabular-nums text-slate-200">{result.predictionId}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-slate-500">Model</dt>
                    <dd className="text-slate-200">{result.modelVersion}</dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-xs uppercase tracking-wide text-slate-500">Created</dt>
                    <dd className="text-slate-200">{formatDate(result.createdAt)}</dd>
                  </div>
                </dl>

                <p className="text-[11px] leading-relaxed text-slate-500">
                  Stored in PostgreSQL by Spring Boot. The browser only displays the response.
                </p>
              </div>
            )}
          </Card>

          <Card title="Reading the result">
            <ul className="space-y-2 text-xs leading-relaxed text-slate-400">
              <li>The white marker is the decision threshold from the model artifact.</li>
              <li>A probability above the threshold is classified as churn.</li>
              <li>Probabilities are calibrated; they are not a certainty for one customer.</li>
              <li>Requesting a prediction never modifies the customer record.</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  )
}
