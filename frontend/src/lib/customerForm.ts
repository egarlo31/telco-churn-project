import type { Customer } from '../types'
import type { CustomerFormValues } from '../schemas/customer'

export function toFormValues(customer: Customer): CustomerFormValues {
  return {
    customerId: customer.customerId,
    gender: customer.gender as CustomerFormValues['gender'],
    seniorCitizen: customer.seniorCitizen,
    partner: customer.partner as CustomerFormValues['partner'],
    dependents: customer.dependents as CustomerFormValues['dependents'],
    phoneService: customer.phoneService as CustomerFormValues['phoneService'],
    multipleLines: customer.multipleLines as CustomerFormValues['multipleLines'],
    internetService: customer.internetService as CustomerFormValues['internetService'],
    onlineSecurity: customer.onlineSecurity as CustomerFormValues['onlineSecurity'],
    onlineBackup: customer.onlineBackup as CustomerFormValues['onlineBackup'],
    deviceProtection: customer.deviceProtection as CustomerFormValues['deviceProtection'],
    techSupport: customer.techSupport as CustomerFormValues['techSupport'],
    streamingTv: customer.streamingTv as CustomerFormValues['streamingTv'],
    streamingMovies: customer.streamingMovies as CustomerFormValues['streamingMovies'],
    contract: customer.contract as CustomerFormValues['contract'],
    paperlessBilling: customer.paperlessBilling as CustomerFormValues['paperlessBilling'],
    paymentMethod: customer.paymentMethod as CustomerFormValues['paymentMethod'],
    tenure: customer.tenure,
    monthlyCharges: customer.monthlyCharges,
    totalCharges: customer.totalCharges,
  }
}

