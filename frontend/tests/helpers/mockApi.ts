import { vi } from 'vitest'
import type { Api } from '../../src/lib/api'
import type { Customer, Page, PredictionResponse } from '../../src/types'

export const sampleCustomer: Customer = {
  customerId: 'CUST-001',
  gender: 'Male',
  seniorCitizen: 1,
  partner: 'Yes',
  dependents: 'No',
  phoneService: 'Yes',
  multipleLines: 'No phone service',
  internetService: 'DSL',
  onlineSecurity: 'No internet service',
  onlineBackup: 'Yes',
  deviceProtection: 'No',
  techSupport: 'Yes',
  streamingTv: 'No',
  streamingMovies: 'No internet service',
  contract: 'Two year',
  paperlessBilling: 'No',
  paymentMethod: 'Mailed check',
  tenure: 42,
  monthlyCharges: 88.88,
  totalCharges: 3732.96,
  churn: 'No',
}

export const samplePrediction: PredictionResponse = {
  requestId: 17,
  predictionId: 23,
  customerId: sampleCustomer.customerId,
  churnProbability: 0.7894,
  churnPrediction: true,
  decisionThreshold: 0.2,
  modelVersion: 'lightgbm-sigmoid-calibrated-v1',
  createdAt: '2026-12-20T00:00:00Z',
}

export function emptyPage(): Page<Customer> {
  return {
    content: [],
    totalElements: 0,
    totalPages: 0,
    number: 0,
    size: 10,
    first: true,
    last: true,
  }
}

export function createMockApi(overrides: Partial<Api> = {}): Api {
  return {
    health: vi.fn(async () => 'OK'),
    listCustomers: vi.fn(async () => emptyPage()),
    getCustomer: vi.fn(),
    createCustomer: vi.fn(),
    updateCustomer: vi.fn(),
    deleteCustomer: vi.fn(),
    predict: vi.fn(),
    getPrediction: vi.fn(),
    ...overrides,
  } as Api
}
