import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../src/lib/api'
import { PredictPage } from '../src/pages/PredictPage'
import { createMockApi, sampleCustomer, samplePrediction } from './helpers/mockApi'

const FEATURE_LABELS: Record<string, string> = {
  tenure: 'Tenure (months)',
  contract: 'Contract',
  gender: 'Gender',
  seniorCitizen: 'Senior citizen',
  partner: 'Partner',
  dependents: 'Dependents',
  phoneService: 'Phone service',
  multipleLines: 'Multiple lines',
  internetService: 'Internet service',
  onlineSecurity: 'Online security',
  onlineBackup: 'Online backup',
  deviceProtection: 'Device protection',
  techSupport: 'Tech support',
  streamingTv: 'Streaming TV',
  streamingMovies: 'Streaming movies',
  paperlessBilling: 'Paperless billing',
  paymentMethod: 'Payment method',
  monthlyCharges: 'Monthly charges (USD)',
  totalCharges: 'Total charges (USD)',
}

type CustomerFeature = keyof typeof sampleCustomer

function expectedValue(field: CustomerFeature): string {
  return String(sampleCustomer[field])
}

async function loadSampleCustomer(api: ReturnType<typeof createMockApi>) {
  const user = userEvent.setup()
  render(<PredictPage api={api} onUnauthorized={vi.fn()} />)

  await user.type(screen.getByLabelText('Search customer ID'), sampleCustomer.customerId)
  await user.click(screen.getByRole('button', { name: 'Load customer' }))

  await screen.findByText('Loaded')
  return user
}

beforeEach(() => {
  vi.restoreAllMocks()
  vi.spyOn(window, 'confirm').mockReturnValue(true)
})

describe('PredictPage - existing customer', () => {
  it('populates all 19 model features after loading', async () => {
    const api = createMockApi({
      getCustomer: vi.fn().mockResolvedValue(sampleCustomer),
    })

    await loadSampleCustomer(api)

    for (const [field, label] of Object.entries(FEATURE_LABELS)) {
      const input = screen.getByLabelText(label) as HTMLInputElement | HTMLSelectElement
      expect(input.value, `${label} (${field})`).toBe(expectedValue(field as CustomerFeature))
    }

    expect(screen.getByLabelText('Customer ID')).toBeDisabled()
    expect(api.updateCustomer).not.toHaveBeenCalled()
  })

  it('keeps add-ons consistent when a base service changes', async () => {
    const api = createMockApi({ getCustomer: vi.fn().mockResolvedValue(sampleCustomer) })
    const user = await loadSampleCustomer(api)

    await user.selectOptions(screen.getByLabelText('Phone service'), 'No')
    await user.selectOptions(screen.getByLabelText('Internet service'), 'No')
    expect(screen.getByLabelText('Multiple lines')).toHaveValue('No phone service')
    expect(screen.getByLabelText('Online security')).toHaveValue('No internet service')
    expect(screen.getByLabelText('Streaming movies')).toHaveValue('No internet service')

    await user.selectOptions(screen.getByLabelText('Internet service'), 'DSL')
    expect(screen.getByLabelText('Online security')).toHaveValue('No')
  })

  it('requests a real prediction without modifying the customer', async () => {
    const api = createMockApi({
      getCustomer: vi.fn().mockResolvedValue(sampleCustomer),
      predict: vi.fn().mockResolvedValue(samplePrediction),
    })

    const user = await loadSampleCustomer(api)
    await user.click(screen.getByRole('button', { name: 'Predict' }))

    expect(api.predict).toHaveBeenCalledWith(sampleCustomer.customerId)
    expect(api.updateCustomer).not.toHaveBeenCalled()
    expect(api.createCustomer).not.toHaveBeenCalled()

    const result = await screen.findByTestId('prediction-result')
    expect(result).toHaveTextContent('Likely to churn')
    expect(screen.getByTestId('churn-probability')).toHaveTextContent('78.9%')
    expect(screen.getByTestId('prediction-request-id')).toHaveTextContent('17')
  })

  it('shows an error for a nonexistent customer ID', async () => {
    const api = createMockApi({
      getCustomer: vi
        .fn()
        .mockRejectedValue(new ApiError(404, 'Customer not found: UNKNOWN')),
    })

    const user = userEvent.setup()
    render(<PredictPage api={api} onUnauthorized={vi.fn()} />)
    await user.type(screen.getByLabelText('Search customer ID'), 'UNKNOWN')
    await user.click(screen.getByRole('button', { name: 'Load customer' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('No customer found with ID "UNKNOWN"')
    expect(screen.queryByText('Loaded')).not.toBeInTheDocument()
  })

  it('logs out on a 401 while loading', async () => {
    const onUnauthorized = vi.fn()
    const api = createMockApi({
      getCustomer: vi.fn().mockRejectedValue(new ApiError(401, 'Unauthorized')),
    })

    const user = userEvent.setup()
    render(<PredictPage api={api} onUnauthorized={onUnauthorized} />)
    await user.type(screen.getByLabelText('Search customer ID'), 'CUST-001')
    await user.click(screen.getByRole('button', { name: 'Load customer' }))

    expect(onUnauthorized).toHaveBeenCalled()
  })

  it('blocks prediction while there are unsaved changes', async () => {
    const api = createMockApi({
      getCustomer: vi.fn().mockResolvedValue(sampleCustomer),
    })

    const user = await loadSampleCustomer(api)
    const predictButton = screen.getByRole('button', { name: 'Predict' })
    expect(predictButton).toBeEnabled()

    const tenure = screen.getByLabelText('Tenure (months)')
    await user.clear(tenure)
    await user.type(tenure, '43')

    expect(screen.getByText('Unsaved changes. Save or discard them before predicting.')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Predict' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Discard changes' }))
    expect(screen.getByRole('button', { name: 'Predict' })).toBeEnabled()
    expect((screen.getByLabelText('Tenure (months)') as HTMLInputElement).value).toBe('42')
  })

  it('saves changes only on an explicit save action', async () => {
    const updated = { ...sampleCustomer, tenure: 43 }
    const api = createMockApi({
      getCustomer: vi.fn().mockResolvedValue(sampleCustomer),
      updateCustomer: vi.fn().mockResolvedValue(updated),
    })

    const user = await loadSampleCustomer(api)
    const tenure = screen.getByLabelText('Tenure (months)')
    await user.clear(tenure)
    await user.type(tenure, '43')

    expect(api.updateCustomer).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(api.updateCustomer).toHaveBeenCalledTimes(1)
    const [customerId, payload] = (api.updateCustomer as ReturnType<typeof vi.fn>).mock.calls[0]
    expect(customerId).toBe(sampleCustomer.customerId)
    expect(payload.customerId).toBe(sampleCustomer.customerId)
    expect(payload.tenure).toBe(43)
    expect(payload.churn).toBe(sampleCustomer.churn)
    expect(await screen.findByText('Customer changes saved.')).toBeVisible()
  })
})

describe('PredictPage - new customer', () => {
  it('creates the customer before predicting', async () => {
    const api = createMockApi({
      createCustomer: vi.fn().mockResolvedValue({ ...sampleCustomer, churn: null }),
      predict: vi.fn().mockResolvedValue(samplePrediction),
    })

    const user = userEvent.setup()
    render(<PredictPage api={api} onUnauthorized={vi.fn()} />)

    await user.click(screen.getByRole('tab', { name: 'New customer' }))
    await user.type(screen.getByLabelText('Customer ID'), 'NEW-001')
    await user.click(screen.getByRole('button', { name: 'Create customer' }))

    expect(api.createCustomer).toHaveBeenCalledTimes(1)
    expect(api.predict).not.toHaveBeenCalled()
    expect(await screen.findByText(/created\. You can now request a prediction/)).toBeVisible()

    await user.click(screen.getByRole('button', { name: 'Predict' }))
    expect(api.predict).toHaveBeenCalledWith(sampleCustomer.customerId)
  })
})
