import { format } from 'date-fns'
import { LogOut } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { GlassCard } from '@/components/common/GlassCard'
import { PageWrapper } from '@/components/common/PageWrapper'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { useAuth } from '@/hooks/useAuth'

function formatDate(iso: string | undefined): string {
  if (!iso) return '-'
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '-' : format(date, 'MMMM d, yyyy')
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  )
}

export default function SettingsPage() {
  const { user, logout } = useAuth()
  const [signingOut, setSigningOut] = useState(false)

  const handleSignOut = async () => {
    setSigningOut(true)
    try {
      await logout()
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <PageWrapper title="Settings" description="Your account details.">
      <GlassCard hoverable={false} className="max-w-2xl space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Account</h2>
          <Button variant="outline" size="sm" asChild>
            <Link to="/profile">Edit profile</Link>
          </Button>
        </div>
        <dl className="divide-y">
          <InfoRow label="Name">{user?.full_name || '-'}</InfoRow>
          <InfoRow label="Email">{user?.email ?? '-'}</InfoRow>
          <InfoRow label="Member since">{formatDate(user?.created_at)}</InfoRow>
          <InfoRow label="Role">
            {user?.is_admin ? (
              <Badge className="bg-gradient-to-r from-violet-600 to-pink-500 text-white">Admin</Badge>
            ) : (
              <Badge variant="secondary">User</Badge>
            )}
          </InfoRow>
        </dl>
        <Separator />
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-medium">Sign out</p>
            <p className="text-sm text-muted-foreground">End your session on this device.</p>
          </div>
          <Button variant="destructive" onClick={handleSignOut} disabled={signingOut}>
            <LogOut aria-hidden="true" />
            Sign out
          </Button>
        </div>
      </GlassCard>
    </PageWrapper>
  )
}
