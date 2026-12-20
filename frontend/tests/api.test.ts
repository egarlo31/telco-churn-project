import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, createApi } from '../src/lib/api'

const credentials = { username: 'user', password: 'pass' }
const api = createApi(credentials)

function mockFetch(response: Partial<Response> & { json?: () => Promise<unknown>; text?: () => Promise<string> }) {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({}),
    text: async () => '',
    ...response,
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('sends the Basic authorization header', async () => {
    const fetchMock = mockFetch({ json: async () => ({ content: [], totalElements: 0 }) })

    await api.listCustomers(0, 10)

    const [, init] = fetchMock.mock.calls[0]
    const headers = new Headers(init.headers)
    expect(headers.get('Authorization')).toBe('Basic dXNlcjpwYXNz')
  })

  it('returns parsed JSON', async () => {
    mockFetch({ json: async () => ({ customerId: 'C-1' }) })

    await expect(api.getCustomer('C-1')).resolves.toEqual({ customerId: 'C-1' })
  })

  it('throws a 401 ApiError for invalid credentials', async () => {
    mockFetch({ ok: false, status: 401, json: async () => ({ error: 'Unauthorized' }) })

    await expect(api.listCustomers(0, 10)).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
    })
  })

  it('exposes field errors from a 400 response', async () => {
    mockFetch({
      ok: false,
      status: 400,
      json: async () => ({
        message: 'Request validation failed.',
        fieldErrors: { tenure: 'must be positive' },
      }),
    })

    await expect(api.createCustomer({} as never)).rejects.toMatchObject({
      status: 400,
      fieldErrors: { tenure: 'must be positive' },
    } satisfies Partial<ApiError>)
  })

  it('surfaces upstream 502/504 messages', async () => {
    mockFetch({
      ok: false,
      status: 502,
      json: async () => ({ message: 'ML service returned an error.' }),
    })

    await expect(api.predict('C-1')).rejects.toMatchObject({
      status: 502,
      message: 'ML service returned an error.',
    })
  })

  it('handles 204 responses', async () => {
    mockFetch({ status: 204 })

    await expect(api.deleteCustomer('C-1')).resolves.toBeUndefined()
  })

  it('falls back to the status when the error body is not JSON', async () => {
    mockFetch({
      ok: false,
      status: 503,
      json: async () => {
        throw new Error('not json')
      },
    })

    await expect(api.listCustomers(0, 1)).rejects.toMatchObject({
      status: 503,
      message: 'Request failed with status 503',
    })
  })
})
