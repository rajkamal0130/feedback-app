import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormField } from '@/components/auth/FormField'
import { GradientButton } from '@/components/common/GradientButton'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/hooks/useAuth'
import { getErrorMessage } from '@/services/api'
import { authService } from '@/services/authService'

const profileSchema = z.object({
  full_name: z.string().trim().min(1, 'Full name is required').max(100, 'Full name must be at most 100 characters'),
})

type ProfileValues = z.infer<typeof profileSchema>

/** Edit the current user's display name. */
export function ProfileForm() {
  const { user, setUser } = useAuth()
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: { full_name: user?.full_name ?? '' },
  })

  useEffect(() => {
    reset({ full_name: user?.full_name ?? '' })
  }, [user?.full_name, reset])

  const onSubmit = handleSubmit(async (values) => {
    try {
      const updated = await authService.updateMe({ full_name: values.full_name })
      setUser(updated)
      toast.success('Profile updated')
    } catch (err: unknown) {
      toast.error(getErrorMessage(err))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <FormField id="profile-email" label="Email" hint="Your email address cannot be changed.">
        <Input id="profile-email" type="email" value={user?.email ?? ''} disabled readOnly />
      </FormField>
      <FormField id="profile-name" label="Full name" error={errors.full_name?.message}>
        <Input
          id="profile-name"
          autoComplete="name"
          aria-invalid={errors.full_name ? true : undefined}
          {...register('full_name')}
        />
      </FormField>
      <div className="flex justify-end">
        <GradientButton type="submit" loading={isSubmitting} disabled={!isDirty}>
          Save changes
        </GradientButton>
      </div>
    </form>
  )
}

export default ProfileForm
