import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const username = process.env.E2E_USER
const password = process.env.E2E_PASSWORD

if (!username || !password) {
  throw new Error('E2E_USER and E2E_PASSWORD must be set')
}

// Unique per run so repeated executions never collide.
const customerId = `E2E-${Date.now()}`

test.describe.configure({ mode: 'serial' })

function authHeader(): Record<string, string> {
  return {
    Authorization: `Basic ${Buffer.from(`${username}:${password}`).toString('base64')}`,
  }
}

async function login(page: Page): Promise<void> {
  await page.goto('/')
  await page.getByLabel('Username').fill(username as string)
  await page.getByLabel('Password').fill(password as string)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

test('rejects invalid credentials', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Username').fill(username as string)
  await page.getByLabel('Password').fill('definitely-wrong')
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page.getByRole('alert')).toContainText('Invalid username or password')
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
})

test('authenticates and shows the dashboard', async ({ page }) => {
  await login(page)

  await expect(page.getByText('Operational')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Served model' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Customers', exact: true })).toBeVisible()
})

test('creates a customer, gets a real prediction and verifies persistence', async ({
  page,
  request,
}) => {
  await login(page)

  await page.getByRole('button', { name: 'Customers' }).click()
  await page.getByRole('button', { name: 'New customer' }).click()
  await page.getByLabel('Customer ID').fill(customerId)
  await page.getByRole('button', { name: 'Create customer' }).click()
  await expect(page.getByRole('cell', { name: customerId })).toBeVisible()

  await page.getByRole('button', { name: 'Churn prediction' }).click()
  await page.getByLabel('Search customer ID').fill(customerId)
  await page.getByRole('button', { name: 'Load customer' }).click()
  await expect(page.getByText('Loaded', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Predict', exact: true }).click()

  const result = page.getByTestId('prediction-result')
  await expect(result).toBeVisible()

  const probabilityText = await page.getByTestId('churn-probability').textContent()
  const displayedPercent = Number.parseFloat((probabilityText ?? '').replace('%', ''))
  expect(Number.isFinite(displayedPercent)).toBe(true)

  const requestIdText = await page.getByTestId('prediction-request-id').textContent()
  const requestId = Number.parseInt(requestIdText ?? '', 10)
  expect(Number.isInteger(requestId)).toBe(true)

  // The prediction was persisted by Spring Boot: read it back through Nginx.
  const stored = await request.get(`/api/predictions/${requestId}`, {
    headers: authHeader(),
  })
  expect(stored.ok()).toBe(true)
  const body = (await stored.json()) as {
    customerId: string
    churnProbability: number
    decisionThreshold: number
  }
  expect(body.customerId).toBe(customerId)
  expect(Math.abs(body.churnProbability * 100 - displayedPercent)).toBeLessThanOrEqual(0.05)
  expect(body.decisionThreshold).toBeGreaterThan(0)

  // Cleanup through the API.
  const deleted = await request.delete(`/api/customers/${customerId}`, {
    headers: authHeader(),
  })
  expect(deleted.ok()).toBe(true)
})

test('rejects invalid form input without calling the API', async ({ page }) => {
  await login(page)

  await page.getByRole('button', { name: 'Churn prediction' }).click()
  await page.getByRole('tab', { name: 'New customer' }).click()
  await page.getByLabel('Customer ID', { exact: true }).fill(customerId)
  await page.getByLabel('Monthly charges (USD)').fill('-5')
  await page.getByRole('button', { name: 'Create customer' }).click()

  await expect(page.getByText('Monthly charges cannot be negative')).toBeVisible()
  await expect(page.getByTestId('prediction-result')).toHaveCount(0)

  await page.getByRole('button', { name: 'Reset' }).click()
})

test('shows an error when the inference service fails', async ({ page, request }) => {
  await login(page)

  // The customer was deleted in the prediction test; recreate it so the
  // pre-inference customer call succeeds.
  const created = await request.post('/api/customers', {
    headers: { ...authHeader(), 'Content-Type': 'application/json' },
    data: {
      customerId,
      gender: 'Female',
      seniorCitizen: 0,
      partner: 'No',
      dependents: 'No',
      phoneService: 'Yes',
      multipleLines: 'No',
      internetService: 'Fiber optic',
      onlineSecurity: 'No',
      onlineBackup: 'No',
      deviceProtection: 'No',
      techSupport: 'No',
      streamingTv: 'No',
      streamingMovies: 'No',
      contract: 'Month-to-month',
      paperlessBilling: 'Yes',
      paymentMethod: 'Electronic check',
      tenure: 2,
      monthlyCharges: 70.7,
      totalCharges: 151.65,
      churn: null,
    },
  })
  expect(created.status()).toBe(201)

  await page.getByRole('button', { name: 'Churn prediction' }).click()
  await page.getByLabel('Search customer ID').fill(customerId)
  await page.getByRole('button', { name: 'Load customer' }).click()
  await expect(page.getByText('Loaded', { exact: true })).toBeVisible()

  await page.route('**/api/predictions', (route) =>
    route.fulfill({
      status: 502,
      contentType: 'application/json',
      body: JSON.stringify({ message: 'ML service returned an error.' }),
    }),
  )

  await page.getByRole('button', { name: 'Predict', exact: true }).click()

  await expect(page.getByRole('alert')).toContainText('inference service could not complete')
  await expect(page.getByTestId('prediction-result')).toHaveCount(0)

  await page.unroute('**/api/predictions')
  await request.delete(`/api/customers/${customerId}`, { headers: authHeader() })
})

test('logout clears the in-memory session', async ({ page }) => {
  await login(page)

  await page.getByRole('button', { name: 'Log out' }).first().click()

  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()

  const storage = await page.evaluate(() => ({
    local: { ...localStorage },
    session: { ...sessionStorage },
  }))
  expect(storage.local).toEqual({})
  expect(storage.session).toEqual({})

  await page.reload()
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
})
