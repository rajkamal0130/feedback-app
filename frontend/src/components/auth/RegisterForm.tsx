import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError, FormField } from '@/components/auth/FormField'
import { GradientButton } from '@/components/common/GradientButton'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/hooks/useAuth'
import { getErrorMessage } from '@/services/api'
import type { User } from '@/types'

/** Password rules shared with the change-password form (bcrypt caps input at 72 bytes). */
// eslint-disable-next-line react-refresh/only-export-components
export const passwordSchema = z
  .string()
  .min(8, 'Password must be at least 8 characters')
  .max(72, 'Password must be at most 72 characters')
  .refine((v) => new TextEncoder().encode(v).length <= 72, 'Password is too long')

const registerSchema = z
  .object({
    full_name: z.string().trim().min(1, 'Full name is required').max(100, 'Full name must be at most 100 characters'),
    email: z.string().trim().min(1, 'Email is required').pipe(z.email('Enter a valid email address')),
    password: passwordSchema,
    confirm_password: z.string().min(1, 'Please confirm your password'),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: 'Passwords do not match',
    path: ['confirm_password'],
  })

type RegisterValues = z.infer<typeof registerSchema>

export interface RegisterFormProps {
  onSuccess?: (user: User) => void
}

export function RegisterForm({ onSuccess }: RegisterFormProps) {
  const { register: registerAccount } = useAuth()
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { full_name: '', email: '', password: '', confirm_password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null)
    try {
      const user = await registerAccount({
        email: values.email,
        password: values.password,
        full_name: values.full_name,
      })
      onSuccess?.(user)
    } catch (err: unknown) {
      setServerError(getErrorMessage(err))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <FormError message={serverError} />
      <FormField id="register-name" label="Full name" error={errors.full_name?.message}>
        <Input
          id="register-name"
          autoComplete="name"
          placeholder="Ada Lovelace"
          aria-invalid={errors.full_name ? true : undefined}
          {...register('full_name')}
        />
      </FormField>
      <FormField id="register-email" label="Email" error={errors.email?.message}>
        <Input
          id="register-email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          aria-invalid={errors.email ? true : undefined}
          {...register('email')}
        />
      </FormField>
      <FormField
        id="register-password"
        label="Password"
        error={errors.password?.message}
        hint="At least 8 characters."
      >
        <Input
          id="register-password"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.password ? true : undefined}
          {...register('password')}
        />
      </FormField>
      <FormField id="register-confirm" label="Confirm password" error={errors.confirm_password?.message}>
        <Input
          id="register-confirm"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.confirm_password ? true : undefined}
          {...register('confirm_password')}
        />
      </FormField>
      <GradientButton type="submit" fullWidth size="lg" loading={isSubmitting}>
        Create account
      </GradientButton>
    </form>
  )
}

export default RegisterForm
