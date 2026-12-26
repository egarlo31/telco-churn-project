import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../src/pages/DashboardPage'
import { createMockApi } from './helpers/mockApi'

describe('DashboardPage', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('stops loading and reports every request that fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 500 })))
    const api = createMockApi({
      listCustomers: vi.fn().mockRejectedValue(new Error('Customers are down')),
    })
    render(<DashboardPage api={api} onUnauthorized={vi.fn()} />)

    expect(await screen.findByText('Customers are down')).toBeInTheDocument()
    expect(await screen.findByText(/Could not load .*model-info/)).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())
  })
})
