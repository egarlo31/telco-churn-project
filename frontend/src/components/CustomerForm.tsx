import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import type { Customer } from '../types'
import { customerSchema, emptyCustomer } from '../schemas/customer'
import type { CustomerFormValues } from '../schemas/customer'
import { toFormValues } from '../lib/customerForm'
import { CustomerFields } from './CustomerFields'
import { ErrorBanner, PrimaryButton, SecondaryButton } from './ui'

interface CustomerFormProps {
  initial?: Customer
  submitLabel: string
  busy?: boolean
  serverError?: string | null
  fieldErrors?: Record<string, string>
  onSubmit: (values: CustomerFormValues) => void
  onCancel: () => void
  cancelLabel?: string
}

export function CustomerForm({
  initial,
  submitLabel,
  busy = false,
  serverError,
  fieldErrors,
  onSubmit,
  onCancel,
  cancelLabel = 'Cancel',
}: CustomerFormProps) {
  const {
    register,
    handleSubmit,
    setError,
    getValues,
    setValue,
    formState: { errors },
  } = useForm<CustomerFormValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: initial ? toFormValues(initial) : emptyCustomer,
  })

  useEffect(() => {
    for (const [field, message] of Object.entries(fieldErrors ?? {})) {
      if (field in emptyCustomer) {
        setError(field as keyof CustomerFormValues, { type: 'server', message })
      }
    }
  }, [fieldErrors, setError])

  return (
    <form className="space-y-6" onSubmit={handleSubmit(onSubmit)} noValidate>
      {serverError && <ErrorBanner message={serverError} />}

      <CustomerFields
        register={register}
        errors={errors}
        getValues={getValues}
        setValue={setValue}
        lockCustomerId={Boolean(initial)}
      />

      <div className="flex flex-wrap gap-3 border-t border-slate-800 pt-4">
        <PrimaryButton type="submit" loading={busy}>
          {submitLabel}
        </PrimaryButton>
        <SecondaryButton type="button" onClick={onCancel}>
          {cancelLabel}
        </SecondaryButton>
      </div>
    </form>
  )
}
