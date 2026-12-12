import { MessageSquareHeart } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, Outlet } from 'react-router-dom'

import { GlassCard } from '@/components/common/GlassCard'
import { MeshBackground } from '@/components/common/MeshBackground'
import { cn } from '@/lib/utils'

export interface AuthLayoutProps {
  /** Card heading, e.g. "Welcome back". */
  title?: ReactNode
  subtitle?: ReactNode
  /** Content under the card (e.g. "Don't have an account? Sign up"). */
  footer?: ReactNode
  /** Card content; defaults to nested route `<Outlet />`. */
  children?: ReactNode
  className?: string
}

/** Centered glass card on a gradient mesh background, for login/register. */
export function AuthLayout({ title, subtitle, footer, children, className }: AuthLayoutProps) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <MeshBackground />
      <Link to="/" className="mb-8 flex items-center gap-2">
        <span className="flex size-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-pink-500 text-white shadow-lg shadow-violet-500/30">
          <MessageSquareHeart className="size-5" aria-hidden="true" />
        </span>
        <span className="text-2xl font-bold tracking-tight">FeedbackHub</span>
      </Link>
      <GlassCard hoverable={false} className={cn('w-full max-w-md p-8', className)}>
        {(title !== undefined || subtitle !== undefined) && (
          <div className="mb-6 space-y-1 text-center">
            {title !== undefined && <h1 className="text-2xl font-bold tracking-tight">{title}</h1>}
            {subtitle !== undefined && <p className="text-sm text-muted-foreground">{subtitle}</p>}
          </div>
        )}
        {children ?? <Outlet />}
      </GlassCard>
      {footer !== undefined && <div className="mt-6 text-sm text-muted-foreground">{footer}</div>}
    </div>
  )
}
