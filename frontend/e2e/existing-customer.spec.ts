import { expect, test } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'

const username = process.env.E2E_USER
const password = process.env.E2E_PASSWORD

if (!username || !password) {
  throw new Error('E2E_USER and E2E_PASSWORD must be set')
}

const baseURL = process.env.E2E_BASE_URL ?? 'http://localhost:3000'
const customerId = `EXIST-${Date.now()}`

const CUSTOMER = {
  customerId,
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

const FEATURE_FIELDS: Array<[label: string, key: keyof typeof CUSTOMER]> = [
  ['Tenure (months)', 'tenure'],
  ['Contract', 'contract'],
  ['Gender', 'gender'],
  ['Senior citizen', 'seniorCitizen'],
  ['Partner', 'partner'],
  ['Dependents', 'dependents'],
  ['Phone service', 'phoneService'],
  ['Multiple lines', 'multipleLines'],
  ['Internet service', 'internetService'],
  ['Online security', 'onlineSecurity'],
  ['Online backup', 'onlineBackup'],
  ['Device protection', 'deviceProtection'],
  ['Tech support', 'techSupport'],
  ['Streaming TV', 'streamingTv'],
  ['Streaming movies', 'streamingMovies'],
  ['Paperless billing', 'paperlessBilling'],
  ['Payment method', 'paymentMethod'],
  ['Monthly charges (USD)', 'monthlyCharges'],
  ['Total charges (USD)', 'totalCharges'],
]

let api: APIRequestContext

function authHeader(): Record<string, string> {
  return {
    Authorization: `Basic ${Buffer.from(`${username}:${password}`).toString('base64')}`,
  }
}

test.beforeAll(async ({ playwright }) => {
  api = await playwright.request.newContext({
    baseURL,
    extraHTTPHeaders: authHeader(),
  })
  const created = await api.post('/api/customers', { data: CUSTOMER })
  expect(created.status(), await created.text()).toBe(201)
})

test.afterAll(async () => {
  await api.delete(`/api/customers/${customerId}`)
  await api.dispose()
})

async function login(page: Page): Promise<void> {
  await page.goto('/')
  await page.getByLabel('Username').fill(username as string)
  await page.getByLabel('Password').fill(password as string)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

async function loadCustomer(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Churn prediction' }).click()
  await page.getByLabel('Search customer ID').fill(customerId)
  await page.getByRole('button', { name: 'Load customer' }).click()
  await expect(page.getByText('Loaded', { exact: true })).toBeVisible()
}

test('loads an existing customer and populates all 19 features', async ({ page }) => {
  await login(page)
  await loadCustomer(page)

  for (const [label, key] of FEATURE_FIELDS) {
    await expect(page.getByLabel(label)).toHaveValue(String(CUSTOMER[key]))
  }

  await expect(page.getByLabel('Customer ID', { exact: true })).toHaveValue(customerId)
  await expect(page.getByLabel('Customer ID', { exact: true })).toBeDisabled()
})

test('generates a real prediction and leaves the customer unchanged', async ({ page }) => {
  await login(page)
  await loadCustomer(page)

  const before = await (await api.get(`/api/customers/${customerId}`)).json()

  await page.getByRole('button', { name: 'Predict', exact: true }).click()
  await expect(page.getByTestId('prediction-result')).toBeVisible()

  const displayed = Number.parseFloat(
    ((await page.getByTestId('churn-probability').textContent()) ?? '').replace('%', ''),
  )
  const requestId = Number.parseInt(
    (await page.getByTestId('prediction-request-id').textContent()) ?? '',
    10,
  )

  const stored = await (await api.get(`/api/predictions/${requestId}`)).json()
  expect(stored.customerId).toBe(customerId)
  expect(Math.abs(stored.churnProbability * 100 - displayed)).toBeLessThanOrEqual(0.051)

  const after = await (await api.get(`/api/customers/${customerId}`)).json()
  expect(after).toEqual(before)
})

test('Customers table Predict action preloads the customer', async ({ page }) => {
  await login(page)

  await page.getByRole('button', { name: 'Customers' }).click()
  const row = page.getByRole('row', { name: new RegExp(customerId) })
  await row.getByRole('button', { name: 'Predict', exact: true }).click()

  await expect(page.getByRole('heading', { name: 'Churn prediction' })).toBeVisible()
  await expect(page.getByLabel('Search customer ID')).toHaveValue(customerId)
  await expect(page.getByText('Loaded', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Tenure (months)')).toHaveValue(String(CUSTOMER.tenure))
})

test('handles a nonexistent customer ID', async ({ page }) => {
  await login(page)

  await page.getByRole('button', { name: 'Churn prediction' }).click()
  await page.getByLabel('Search customer ID').fill('DOES-NOT-EXIST-999')
  await page.getByRole('button', { name: 'Load customer' }).click()

  await expect(page.getByRole('alert')).toContainText('No customer found with ID')
  await expect(page.getByText('Loaded', { exact: true })).toHaveCount(0)
})

test('blocks prediction while there are unsaved changes', async ({ page }) => {
  await login(page)
  await loadCustomer(page)

  await page.getByLabel('Tenure (months)').fill('43')

  await expect(
    page.getByText('Unsaved changes. Save or discard them before predicting.'),
  ).toBeVisible()
  await expect(page.getByRole('button', { name: 'Predict', exact: true })).toBeDisabled()

  await page.getByRole('button', { name: 'Discard changes' }).click()
  await expect(page.getByRole('button', { name: 'Predict', exact: true })).toBeEnabled()
  await expect(page.getByLabel('Tenure (months)')).toHaveValue(String(CUSTOMER.tenure))
})
