import { describe, expect, it } from 'vitest'
import { customerSchema, emptyCustomer } from '../src/schemas/customer'

describe('customerSchema', () => {
  it('accepts a complete customer', () => {
    expect(
      customerSchema.safeParse({ ...emptyCustomer, customerId: 'C-001' }).success,
    ).toBe(true)
  })

  it('rejects the empty customer ID of the initial form state', () => {
    const result = customerSchema.safeParse(emptyCustomer)
    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues[0]?.path).toEqual(['customerId'])
    }
  })

  it('rejects an empty customer ID', () => {
    const result = customerSchema.safeParse({ ...emptyCustomer, customerId: '   ' })
    expect(result.success).toBe(false)
  })

  it('rejects negative charges and tenure', () => {
    expect(customerSchema.safeParse({ ...emptyCustomer, tenure: -1 }).success).toBe(false)
    expect(customerSchema.safeParse({ ...emptyCustomer, monthlyCharges: -0.01 }).success).toBe(
      false,
    )
    expect(customerSchema.safeParse({ ...emptyCustomer, totalCharges: -10 }).success).toBe(false)
  })

  it('rejects values outside the allowed categories', () => {
    expect(
      customerSchema.safeParse({ ...emptyCustomer, contract: 'Three year' }).success,
    ).toBe(false)
    expect(
      customerSchema.safeParse({ ...emptyCustomer, internetService: 'Cable' }).success,
    ).toBe(false)
  })

  it('rejects NaN from an empty number input', () => {
    expect(customerSchema.safeParse({ ...emptyCustomer, tenure: Number.NaN }).success).toBe(
      false,
    )
  })

  it.each([
    ['tenure', 101],
    ['monthlyCharges', 1e12],
    ['totalCharges', 1e12],
    ['monthlyCharges', 70.705],
    ['customerId', 'a/b'],
    ['customerId', 'a%b'],
    ['customerId', '..'],
    ['multipleLines', 'No phone service'],
    ['streamingTv', 'No internet service'],
    ['phoneService', 'No'],
    ['internetService', 'No'],
  ])('rejects %s = %s, which the API would reject', (field, value) => {
    const customer = { ...emptyCustomer, customerId: 'C-001', [field]: value }
    expect(customerSchema.safeParse(customer).success).toBe(false)
  })
})
