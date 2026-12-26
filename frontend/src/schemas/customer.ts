import { z } from 'zod'

export const YES_NO = ['Yes', 'No'] as const
export const YES_NO_PHONE = ['Yes', 'No', 'No phone service'] as const
export const YES_NO_INTERNET = ['Yes', 'No', 'No internet service'] as const
export const INTERNET_SERVICE = ['Fiber optic', 'DSL', 'No'] as const
export const CONTRACT = ['Month-to-month', 'One year', 'Two year'] as const
export const PAYMENT_METHOD = [
  'Electronic check',
  'Mailed check',
  'Bank transfer (automatic)',
  'Credit card (automatic)',
] as const
export const GENDER = ['Female', 'Male'] as const

/** Add-ons that only exist when the customer has internet service. */
export const INTERNET_ADD_ONS = [
  'onlineSecurity',
  'onlineBackup',
  'deviceProtection',
  'techSupport',
  'streamingTv',
  'streamingMovies',
] as const

// Same limits as the API (CustomerRequest.java).
const MAX_CHARGES = 99_999_999.99
const hasCents = (value: number) => Number(value.toFixed(2)) === value
const CENTS_MESSAGE = 'Use at most two decimals'
// Characters the API cannot accept in a URL path segment.
// eslint-disable-next-line no-control-regex
const CUSTOMER_ID = /^(?!\.{1,2}$)[^/\\;%\u0000-\u001f\u007f\u2028\u2029]*$/

const customerFields = z.object({
  customerId: z
    .string()
    .trim()
    .min(1, 'Customer ID is required')
    .max(50, 'Customer ID must be at most 50 characters')
    .regex(CUSTOMER_ID, 'Customer ID cannot contain / \\ ; or %'),
  gender: z.enum(GENDER),
  seniorCitizen: z.number().int().min(0).max(1),
  partner: z.enum(YES_NO),
  dependents: z.enum(YES_NO),
  phoneService: z.enum(YES_NO),
  multipleLines: z.enum(YES_NO_PHONE),
  internetService: z.enum(INTERNET_SERVICE),
  onlineSecurity: z.enum(YES_NO_INTERNET),
  onlineBackup: z.enum(YES_NO_INTERNET),
  deviceProtection: z.enum(YES_NO_INTERNET),
  techSupport: z.enum(YES_NO_INTERNET),
  streamingTv: z.enum(YES_NO_INTERNET),
  streamingMovies: z.enum(YES_NO_INTERNET),
  contract: z.enum(CONTRACT),
  paperlessBilling: z.enum(YES_NO),
  paymentMethod: z.enum(PAYMENT_METHOD),
  tenure: z.number().int().min(0, 'Tenure cannot be negative').max(100, 'Tenure cannot exceed 100 months'),
  monthlyCharges: z.number().min(0, 'Monthly charges cannot be negative').max(MAX_CHARGES, 'Monthly charges are too high').refine(hasCents, CENTS_MESSAGE),
  totalCharges: z.number().min(0, 'Total charges cannot be negative').max(MAX_CHARGES, 'Total charges are too high').refine(hasCents, CENTS_MESSAGE),
})

export const customerSchema = customerFields.superRefine((customer, context) => {
  const check = (
    field: 'multipleLines' | (typeof INTERNET_ADD_ONS)[number],
    absent: boolean,
    absentValue: string,
  ) => {
    if (absent === (customer[field] === absentValue)) return
    context.addIssue({
      code: 'custom',
      path: [field],
      message: absent
        ? `Must be "${absentValue}"`
        : `Cannot be "${absentValue}" while the service is active`,
    })
  }
  check('multipleLines', customer.phoneService === 'No', 'No phone service')
  for (const field of INTERNET_ADD_ONS) {
    check(field, customer.internetService === 'No', 'No internet service')
  }
})

export type CustomerFormValues = z.infer<typeof customerSchema>

export const emptyCustomer: CustomerFormValues = {
  customerId: '',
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
  tenure: 1,
  monthlyCharges: 50,
  totalCharges: 50,
}
