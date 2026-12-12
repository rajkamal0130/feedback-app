import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormError, FormField } from '@/components/auth/FormField'
import { passwordSchema } from '@/components/auth/RegisterForm'
import { GradientButton } from '@/components/common/GradientButton'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/hooks/useAuth'
import { getErrorMessage } from '@/services/api'
import { authService } from '@/services/authService'

const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, 'Current password is required'),
    new_password: passwordSchema,
    confirm_password: z.string().min(1, 'Please confirm your new password'),
  })
  .refine((d) => d.new_password === d.confirm_password, {
    message: 'Passwords do not match',
    path: ['confirm_password'],
  })
  .refine((d) => d.new_password !== d.current_password, {
    message: 'New password must be different from the current one',
    path: ['new_password'],
  })

type ChangePasswordValues = z.infer<typeof changePasswordSchema>

/**
 * Change password. The backend revokes every session on success, so the user
 * is logged out afterwards and asked to sign in again.
 */
export function ChangePasswordForm() {
  const { logout } = useAuth()
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null)
    try {
      await authService.changePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      })
    } catch (err: unknown) {
      setServerError(getErrorMessage(err))
      return
    }
    toast.success('Password changed. Please log in again with your new password.')
    await logout()
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <FormError message={serverError} />
      <FormField id="current-password" label="Current password" error={errors.current_password?.message}>
        <Input
          id="current-password"
          type="password"
          autoComplete="current-password"
          aria-invalid={errors.current_password ? true : undefined}
          {...register('current_password')}
        />
      </FormField>
      <FormField
        id="new-password"
        label="New password"
        error={errors.new_password?.message}
        hint="At least 8 characters."
      >
        <Input
          id="new-password"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.new_password ? true : undefined}
          {...register('new_password')}
        />
      </FormField>
      <FormField id="confirm-new-password" label="Confirm new password" error={errors.confirm_password?.message}>
        <Input
          id="confirm-new-password"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.confirm_password ? true : undefined}
          {...register('confirm_password')}
        />
      </FormField>
      <p className="text-xs text-muted-foreground">You will be signed out of all devices after changing your password.</p>
      <div className="flex justify-end">
        <GradientButton type="submit" loading={isSubmitting}>
          Change password
        </GradientButton>
      </div>
    </form>
  )
}

export default ChangePasswordForm
