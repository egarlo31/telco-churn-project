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

export const customerSchema = z.object({
  customerId: z
    .string()
    .trim()
    .min(1, 'Customer ID is required')
    .max(50, 'Customer ID must be at most 50 characters'),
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
  tenure: z.number().int().min(0, 'Tenure cannot be negative').max(100),
  monthlyCharges: z.number().min(0, 'Monthly charges cannot be negative'),
  totalCharges: z.number().min(0, 'Total charges cannot be negative'),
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
