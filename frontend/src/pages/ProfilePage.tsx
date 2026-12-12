import { ChangePasswordForm } from '@/components/auth/ChangePasswordForm'
import { ProfileForm } from '@/components/auth/ProfileForm'
import { GlassCard } from '@/components/common/GlassCard'
import { PageWrapper } from '@/components/common/PageWrapper'

export default function ProfilePage() {
  return (
    <PageWrapper title="Profile" description="Manage your personal information and password.">
      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard hoverable={false} className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold">Personal information</h2>
            <p className="text-sm text-muted-foreground">Update the name shown across FeedbackHub.</p>
          </div>
          <ProfileForm />
        </GlassCard>
        <GlassCard hoverable={false} className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold">Change password</h2>
            <p className="text-sm text-muted-foreground">Use a strong password you don&apos;t use elsewhere.</p>
          </div>
          <ChangePasswordForm />
        </GlassCard>
      </div>
    </PageWrapper>
  )
}
