import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { CustomersPage } from '../src/pages/CustomersPage'
import { createMockApi, emptyPage, sampleCustomer } from './helpers/mockApi'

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

  it('shows the data of the customer being edited when switching rows', async () => {
    const other = { ...sampleCustomer, customerId: 'CUST-002', tenure: 7 }
    const api = createMockApi({
      listCustomers: vi.fn().mockResolvedValue({
        ...emptyPage(),
        content: [sampleCustomer, other],
        totalElements: 2,
        totalPages: 1,
      }),
    })
    render(<CustomersPage api={api} onUnauthorized={vi.fn()} onPredict={vi.fn()} />)

    const user = userEvent.setup()
    const editButtons = await screen.findAllByRole('button', { name: 'Edit' })
    await user.click(editButtons[0])
    expect(screen.getByLabelText('Customer ID')).toHaveValue('CUST-001')
    await user.click(editButtons[1])

    expect(screen.getByLabelText('Customer ID')).toHaveValue('CUST-002')
    expect(screen.getByLabelText('Tenure (months)')).toHaveValue(7)
  })
})
