import type {
  Credentials,
  Customer,
  CustomerPayload,
  Page,
  PredictionResponse,
} from '../types'
import { encodeBasicAuth } from './auth'

export class ApiError extends Error {
  readonly status: number
  readonly fieldErrors?: Record<string, string>

  constructor(status: number, message: string, fieldErrors?: Record<string, string>) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
  }
}

interface ErrorBody {
  message?: string
  error?: string
  detail?: unknown
  fieldErrors?: Record<string, string>
}

async function request<T>(
  path: string,
  credentials: Credentials,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', encodeBasicAuth(credentials))
  if (init.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(path, { ...init, headers })

  if (!response.ok) {
    let body: ErrorBody = {}
    try {
      body = (await response.json()) as ErrorBody
    } catch {
      // Non-JSON error bodies are reported with the status only.
    }

    const message =
      body.message ??
      (typeof body.detail === 'string' ? body.detail : undefined) ??
      body.error ??
      `Request failed with status ${response.status}`

    throw new ApiError(response.status, message, body.fieldErrors)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export type Api = ReturnType<typeof createApi>

/** API functions bound to in-memory credentials. */
export function createApi(credentials: Credentials) {
  return {
    health: async (): Promise<string> => {
      const response = await fetch('/api/health')
      if (!response.ok) {
        throw new ApiError(response.status, 'Health check failed')
      }
      return response.text()
    },

    listCustomers: (page: number, size: number) =>
      request<Page<Customer>>(`/api/customers?page=${page}&size=${size}`, credentials),

    getCustomer: (customerId: string) =>
      request<Customer>(`/api/customers/${encodeURIComponent(customerId)}`, credentials),

    createCustomer: (payload: CustomerPayload) =>
      request<Customer>('/api/customers', credentials, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),

    updateCustomer: (customerId: string, payload: CustomerPayload) =>
      request<Customer>(`/api/customers/${encodeURIComponent(customerId)}`, credentials, {
        method: 'PUT',
        body: JSON.stringify(payload),
      }),

    deleteCustomer: (customerId: string) =>
      request<void>(`/api/customers/${encodeURIComponent(customerId)}`, credentials, {
        method: 'DELETE',
      }),

    predict: (customerId: string) =>
      request<PredictionResponse>('/api/predictions', credentials, {
        method: 'POST',
        body: JSON.stringify({ customerId }),
      }),

    getPrediction: (requestId: number) =>
      request<PredictionResponse>(`/api/predictions/${requestId}`, credentials),
  }
}
