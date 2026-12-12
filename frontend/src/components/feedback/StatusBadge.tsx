import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { FEEDBACK_STATUS_LABELS, type FeedbackStatus } from '@/types'

const STATUS_CLASSES: Record<FeedbackStatus, string> = {
  new: 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/20',
  under_review: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/20',
  planned: 'bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/20',
  in_progress: 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border-indigo-500/20',
  done: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20',
  closed: 'bg-zinc-500/10 text-zinc-700 dark:text-zinc-300 border-zinc-500/20',
}

export interface StatusBadgeProps {
  status: FeedbackStatus
  className?: string
}

/** Colored pill showing a feedback status label. */
export function StatusBadge({ status, className }: StatusBadgeProps) {
  return (
    <Badge variant="outline" className={cn(STATUS_CLASSES[status], className)}>
      {FEEDBACK_STATUS_LABELS[status]}
    </Badge>
  )
}
