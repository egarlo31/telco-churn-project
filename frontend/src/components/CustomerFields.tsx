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

function Options({ values }: { values: readonly string[] }) {
  return (
    <>
      {values.map((value) => (
        <option key={value} value={value}>
          {value}
        </option>
      ))}
    </>
  )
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

          <Field label="Contract" htmlFor="contract" error={errors.contract?.message}>
            <select id="contract" className={inputClass()} {...register('contract')}>
              <Options values={CONTRACT} />
            </select>
          </Field>
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Demographics</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Gender" htmlFor="gender" error={errors.gender?.message}>
            <select id="gender" className={inputClass()} {...register('gender')}>
              <Options values={GENDER} />
            </select>
          </Field>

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

          <Field label="Partner" htmlFor="partner" error={errors.partner?.message}>
            <select id="partner" className={inputClass()} {...register('partner')}>
              <Options values={YES_NO} />
            </select>
          </Field>

          <Field label="Dependents" htmlFor="dependents" error={errors.dependents?.message}>
            <select id="dependents" className={inputClass()} {...register('dependents')}>
              <Options values={YES_NO} />
            </select>
          </Field>
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Services</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Phone service" htmlFor="phoneService" error={errors.phoneService?.message}>
            <select id="phoneService" className={inputClass()} {...register('phoneService', { onChange: syncPhone })}>
              <Options values={YES_NO} />
            </select>
          </Field>

          <Field label="Multiple lines" htmlFor="multipleLines" error={errors.multipleLines?.message}>
            <select id="multipleLines" className={inputClass()} {...register('multipleLines')}>
              <Options values={YES_NO_PHONE} />
            </select>
          </Field>

          <Field label="Internet service" htmlFor="internetService" error={errors.internetService?.message}>
            <select id="internetService" className={inputClass()} {...register('internetService', { onChange: syncInternet })}>
              <Options values={INTERNET_SERVICE} />
            </select>
          </Field>

          <Field label="Online security" htmlFor="onlineSecurity" error={errors.onlineSecurity?.message}>
            <select id="onlineSecurity" className={inputClass()} {...register('onlineSecurity')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>

          <Field label="Online backup" htmlFor="onlineBackup" error={errors.onlineBackup?.message}>
            <select id="onlineBackup" className={inputClass()} {...register('onlineBackup')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>

          <Field label="Device protection" htmlFor="deviceProtection" error={errors.deviceProtection?.message}>
            <select id="deviceProtection" className={inputClass()} {...register('deviceProtection')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>

          <Field label="Tech support" htmlFor="techSupport" error={errors.techSupport?.message}>
            <select id="techSupport" className={inputClass()} {...register('techSupport')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>

          <Field label="Streaming TV" htmlFor="streamingTv" error={errors.streamingTv?.message}>
            <select id="streamingTv" className={inputClass()} {...register('streamingTv')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>

          <Field label="Streaming movies" htmlFor="streamingMovies" error={errors.streamingMovies?.message}>
            <select id="streamingMovies" className={inputClass()} {...register('streamingMovies')}>
              <Options values={YES_NO_INTERNET} />
            </select>
          </Field>
        </div>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 text-sm font-semibold text-slate-200">Billing</legend>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Paperless billing" htmlFor="paperlessBilling" error={errors.paperlessBilling?.message}>
            <select id="paperlessBilling" className={inputClass()} {...register('paperlessBilling')}>
              <Options values={YES_NO} />
            </select>
          </Field>

          <Field label="Payment method" htmlFor="paymentMethod" error={errors.paymentMethod?.message}>
            <select id="paymentMethod" className={inputClass()} {...register('paymentMethod')}>
              <Options values={PAYMENT_METHOD} />
            </select>
          </Field>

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
