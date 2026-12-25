import type {
  FieldErrors,
  UseFormGetValues,
  UseFormRegister,
  UseFormSetValue,
} from 'react-hook-form'
import {
  CONTRACT,
  GENDER,
  INTERNET_ADD_ONS,
  INTERNET_SERVICE,
  PAYMENT_METHOD,
  YES_NO,
  YES_NO_INTERNET,
  YES_NO_PHONE,
} from '../schemas/customer'
import type { CustomerFormValues } from '../schemas/customer'
import { Field } from './ui'
import { inputClass } from '../lib/uiStyles'

interface CustomerFieldsProps {
  register: UseFormRegister<CustomerFormValues>
  errors: FieldErrors<CustomerFormValues>
  getValues: UseFormGetValues<CustomerFormValues>
  setValue: UseFormSetValue<CustomerFormValues>
  lockCustomerId?: boolean
}

/** The 19 raw model features plus the customer identifier. */
export function CustomerFields({
  register,
  errors,
  getValues,
  setValue,
  lockCustomerId = false,
}: CustomerFieldsProps) {
  // Keep add-ons consistent with the base service so that switching a service
  // on or off does not leave a combination the API rejects.
  const options = { shouldDirty: true, shouldValidate: true } as const
  const syncPhone = () => {
    if (getValues('phoneService') === 'No') {
      setValue('multipleLines', 'No phone service', options)
    } else if (getValues('multipleLines') === 'No phone service') {
      setValue('multipleLines', 'No', options)
    }
  }
  const syncInternet = () => {
    const absent = getValues('internetService') === 'No'
    for (const field of INTERNET_ADD_ONS) {
      if (absent) {
        setValue(field, 'No internet service', options)
      } else if (getValues(field) === 'No internet service') {
        setValue(field, 'No', options)
      }
    }
  }

  const select = (
    name: keyof CustomerFormValues,
    label: string,
    values: readonly string[],
    onChange?: () => void,
  ) => (
    <Field label={label} htmlFor={name} error={errors[name]?.message}>
      <select id={name} className={inputClass()} {...register(name, { onChange })}>
        {values.map((value) => (
          <option key={value} value={value}>
            {value}
          </option>
        ))}
      </select>
    </Field>
  )

  return (
    <>
      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Account</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Customer ID" htmlFor="customerId" error={errors.customerId?.message}>
            <input
              id="customerId"
              disabled={lockCustomerId}
              aria-invalid={Boolean(errors.customerId)}
              className={inputClass(Boolean(errors.customerId))}
              {...register('customerId')}
            />
          </Field>

          <Field label="Tenure (months)" htmlFor="tenure" error={errors.tenure?.message}>
            <input
              id="tenure"
              type="number"
              min={0}
              max={100}
              aria-invalid={Boolean(errors.tenure)}
              className={inputClass(Boolean(errors.tenure))}
              {...register('tenure', { valueAsNumber: true })}
            />
          </Field>

          {select('contract', 'Contract', CONTRACT)}
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Demographics</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {select('gender', 'Gender', GENDER)}

          <Field label="Senior citizen" htmlFor="seniorCitizen" error={errors.seniorCitizen?.message}>
            <select
              id="seniorCitizen"
              className={inputClass()}
              {...register('seniorCitizen', { valueAsNumber: true })}
            >
              <option value={0}>No</option>
              <option value={1}>Yes</option>
            </select>
          </Field>

          {select('partner', 'Partner', YES_NO)}
          {select('dependents', 'Dependents', YES_NO)}
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Services</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {select('phoneService', 'Phone service', YES_NO, syncPhone)}
          {select('multipleLines', 'Multiple lines', YES_NO_PHONE)}
          {select('internetService', 'Internet service', INTERNET_SERVICE, syncInternet)}
          {select('onlineSecurity', 'Online security', YES_NO_INTERNET)}
          {select('onlineBackup', 'Online backup', YES_NO_INTERNET)}
          {select('deviceProtection', 'Device protection', YES_NO_INTERNET)}
          {select('techSupport', 'Tech support', YES_NO_INTERNET)}
          {select('streamingTv', 'Streaming TV', YES_NO_INTERNET)}
          {select('streamingMovies', 'Streaming movies', YES_NO_INTERNET)}
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Billing</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {select('paperlessBilling', 'Paperless billing', YES_NO)}
          {select('paymentMethod', 'Payment method', PAYMENT_METHOD)}

          <Field label="Monthly charges (USD)" htmlFor="monthlyCharges" error={errors.monthlyCharges?.message}>
            <input
              id="monthlyCharges"
              type="number"
              step="0.01"
              min={0}
              aria-invalid={Boolean(errors.monthlyCharges)}
              className={inputClass(Boolean(errors.monthlyCharges))}
              {...register('monthlyCharges', { valueAsNumber: true })}
            />
          </Field>

          <Field label="Total charges (USD)" htmlFor="totalCharges" error={errors.totalCharges?.message}>
            <input
              id="totalCharges"
              type="number"
              step="0.01"
              min={0}
              aria-invalid={Boolean(errors.totalCharges)}
              className={inputClass(Boolean(errors.totalCharges))}
              {...register('totalCharges', { valueAsNumber: true })}
            />
          </Field>
        </div>
      </fieldset>
    </>
  )
}
