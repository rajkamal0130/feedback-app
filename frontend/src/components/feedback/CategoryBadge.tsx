import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { FEEDBACK_CATEGORY_LABELS, type FeedbackCategory } from '@/types'

const CATEGORY_CLASSES: Record<FeedbackCategory, string> = {
  bug: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/20',
  feature_request: 'bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/20',
  improvement: 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/20',
  praise: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20',
  other: 'bg-zinc-500/10 text-zinc-700 dark:text-zinc-300 border-zinc-500/20',
}

export interface CategoryBadgeProps {
  category: FeedbackCategory
  className?: string
}

/** Colored pill showing a feedback category label. */
export function CategoryBadge({ category, className }: CategoryBadgeProps) {
  return (
    <Badge variant="outline" className={cn(CATEGORY_CLASSES[category], className)}>
      {FEEDBACK_CATEGORY_LABELS[category]}
    </Badge>
  )
}
