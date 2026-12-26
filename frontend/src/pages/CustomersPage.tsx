import { useCallback, useEffect, useState } from 'react'
import type { Api } from '../lib/api'
import { ApiError } from '../lib/api'
import type { Customer, CustomerPayload, Page } from '../types'
import { CustomerForm } from '../components/CustomerForm'
import type { CustomerFormValues } from '../schemas/customer'
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PrimaryButton,
  SecondaryButton,
  Spinner,
} from '../components/ui'

interface CustomersPageProps {
  api: Api
  onUnauthorized: () => void
  onPredict: (customerId: string) => void
}

const PAGE_SIZE = 10

function toPayload(values: CustomerFormValues, churn: string | null): CustomerPayload {
  return { ...values, churn }
}

export function CustomersPage({ api, onUnauthorized, onPredict }: CustomersPageProps) {
  const [page, setPage] = useState(0)
  const [reloadToken, setReloadToken] = useState(0)
  const [data, setData] = useState<Page<Customer> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState<Customer | 'new' | null>(null)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  const handleFailure = useCallback(
    (caught: unknown): string => {
      if (caught instanceof ApiError) {
        if (caught.status === 401) {
          onUnauthorized()
          return 'Session expired. Please sign in again.'
        }
        if (caught.fieldErrors) setFieldErrors(caught.fieldErrors)
        return caught.message
      }
      return caught instanceof Error ? caught.message : 'Unexpected error.'
    },
    [onUnauthorized],
  )

  const reload = useCallback(() => {
    setLoading(true)
    setReloadToken((value) => value + 1)
  }, [])

  // State is only updated from promise callbacks, never synchronously in the
  // effect body (react-hooks/set-state-in-effect).
  useEffect(() => {
    let active = true
    api
      .listCustomers(page, PAGE_SIZE)
      .then((result) => {
        if (!active) return
        setData(result)
        setError(null)
      })
      .catch((caught: unknown) => {
        if (active) setError(handleFailure(caught))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [api, page, reloadToken, handleFailure])

  async function handleSubmit(values: CustomerFormValues) {
    setBusy(true)
    setFormError(null)
    setFieldErrors({})
    try {
      if (editing === 'new') {
        await api.createCustomer(toPayload(values, null))
      } else if (editing) {
        await api.updateCustomer(editing.customerId, toPayload(values, editing.churn))
      }
      setEditing(null)
      reload()
    } catch (caught) {
      setFormError(handleFailure(caught))
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete(customer: Customer) {
    if (!window.confirm(`Delete customer ${customer.customerId} and its predictions?`)) {
      return
    }
    setError(null)
    try {
      await api.deleteCustomer(customer.customerId)
      if (data && data.content.length === 1 && page > 0) {
        setLoading(true)
        setPage(page - 1)
      } else {
        reload()
      }
    } catch (caught) {
      setError(handleFailure(caught))
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Customers</h1>
          <p className="mt-1 text-sm text-slate-500">
            Create, inspect, update and delete customer records.
          </p>
        </div>
        <PrimaryButton
          type="button"
          onClick={() => {
            setEditing('new')
            setFormError(null)
            setFieldErrors({})
          }}
        >
          New customer
        </PrimaryButton>
      </header>

      {error && <ErrorBanner message={error} />}

      {editing && (
        <Card
          title={editing === 'new' ? 'Create customer' : `Edit ${editing.customerId}`}
          subtitle="Values are validated in the browser and again by Spring Boot."
        >
          <CustomerForm
            // A new form per customer: the default values are only read on mount.
            key={editing === 'new' ? 'new' : `edit:${editing.customerId}`}
            initial={editing === 'new' ? undefined : editing}
            submitLabel={editing === 'new' ? 'Create customer' : 'Save changes'}
            busy={busy}
            serverError={formError}
            fieldErrors={fieldErrors}
            onSubmit={handleSubmit}
            onCancel={() => setEditing(null)}
          />
        </Card>
      )}

      <Card
        title="Customer directory"
        subtitle={data ? `${data.totalElements} record(s)` : undefined}
        action={
          <SecondaryButton type="button" onClick={reload} disabled={loading}>
            Refresh
          </SecondaryButton>
        }
      >
        {loading && <Spinner />}

        {!loading && data && data.content.length === 0 && (
          <EmptyState
            title="No customers yet"
            description="Create a customer to request a churn prediction."
          />
        )}

        {!loading && data && data.content.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-800 text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                  <th className="px-3 py-2">Customer</th>
                  <th className="px-3 py-2">Contract</th>
                  <th className="px-3 py-2">Tenure</th>
                  <th className="px-3 py-2">Monthly</th>
                  <th className="px-3 py-2">Internet</th>
                  <th className="px-3 py-2">Churn label</th>
                  <th className="px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.content.map((customer) => (
                  <tr key={customer.customerId} className="text-slate-300">
                    <td className="px-3 py-3 font-medium text-slate-100">{customer.customerId}</td>
                    <td className="px-3 py-3">{customer.contract}</td>
                    <td className="px-3 py-3 tabular-nums">{customer.tenure}</td>
                    <td className="px-3 py-3 tabular-nums">
                      ${customer.monthlyCharges.toFixed(2)}
                    </td>
                    <td className="px-3 py-3">{customer.internetService}</td>
                    <td className="px-3 py-3">
                      {customer.churn ? (
                        <Badge tone={customer.churn === 'Yes' ? 'danger' : 'success'}>
                          {customer.churn}
                        </Badge>
                      ) : (
                        <span className="text-slate-600">unknown</span>
                      )}
                    </td>
                    <td className="px-3 py-3 text-right">
                      <div className="inline-flex gap-2">
                        <button
                          type="button"
                          onClick={() => onPredict(customer.customerId)}
                          className="rounded-md border border-cyan-500/40 px-2 py-1 text-xs text-cyan-300 hover:border-cyan-400 hover:text-cyan-200"
                        >
                          Predict
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditing(customer)
                            setFormError(null)
                            setFieldErrors({})
                          }}
                          className="rounded-md border border-slate-700 px-2 py-1 text-xs hover:border-slate-500 hover:text-white"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(customer)}
                          className="rounded-md border border-rose-500/40 px-2 py-1 text-xs text-rose-300 hover:border-rose-400 hover:text-rose-200"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && data.totalPages > 1 && (
          <div className="mt-4 flex items-center justify-between text-sm text-slate-400">
            <span>
              Page {data.number + 1} of {data.totalPages}
            </span>
            <div className="flex gap-2">
              <SecondaryButton
                type="button"
                disabled={data.first}
                onClick={() => {
                  setLoading(true)
                  setPage((value) => Math.max(0, value - 1))
                }}
              >
                Previous
              </SecondaryButton>
              <SecondaryButton
                type="button"
                disabled={data.last}
                onClick={() => {
                  setLoading(true)
                  setPage((value) => value + 1)
                }}
              >
                Next
              </SecondaryButton>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
