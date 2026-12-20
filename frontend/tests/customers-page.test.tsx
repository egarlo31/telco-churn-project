import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { CustomersPage } from '../src/pages/CustomersPage'
import { createMockApi, sampleCustomer } from './helpers/mockApi'

describe('CustomersPage', () => {
  it('offers a Predict action per row that preloads the customer', async () => {
    const onPredict = vi.fn()
    const api = createMockApi({
      listCustomers: vi.fn().mockResolvedValue({
        content: [sampleCustomer],
        totalElements: 1,
        totalPages: 1,
        number: 0,
        size: 10,
        first: true,
        last: true,
      }),
    })

    render(
      <CustomersPage api={api} onUnauthorized={vi.fn()} onPredict={onPredict} />,
    )

    const row = (await screen.findByRole('cell', { name: sampleCustomer.customerId }))
      .closest('tr') as HTMLElement
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Predict' }))

    expect(row).toBeInTheDocument()
    expect(onPredict).toHaveBeenCalledWith(sampleCustomer.customerId)
  })
})
