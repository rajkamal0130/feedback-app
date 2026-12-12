import { Eye } from 'lucide-react'

import { cn } from '@/lib/utils'
import type { Project } from '@/types'

export interface ReadOnlyBannerProps {
  project: Project
  className?: string
}

/** Alert shown when an admin views a project owned by another user. */
export function ReadOnlyBanner({ project, className }: ReadOnlyBannerProps) {
  return (
    <div
      role="status"
      data-testid="read-only-banner"
      className={cn(
        'flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-900 dark:text-amber-200',
        className,
      )}
    >
      <Eye className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <p>
        <span className="font-semibold">Read-only</span>
        {` — this project belongs to ${project.owner_name} (${project.owner_email}). Admins can view but not change it.`}
      </p>
    </div>
  )
}

export default ReadOnlyBanner
