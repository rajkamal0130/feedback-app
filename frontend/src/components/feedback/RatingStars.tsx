import { Star } from 'lucide-react'

import { cn } from '@/lib/utils'

export interface RatingStarsProps {
  /** 1–5, or null/undefined for "no rating". */
  rating: number | null | undefined
  size?: 'sm' | 'md'
  className?: string
}

/** Read-only 5-star rating display. */
export function RatingStars({ rating, size = 'sm', className }: RatingStarsProps) {
  if (rating === null || rating === undefined) {
    return <span className={cn('text-xs text-muted-foreground', className)}>—</span>
  }
  const iconSize = size === 'sm' ? 'size-3.5' : 'size-5'
  return (
    <span
      role="img"
      aria-label={`${rating} out of 5 stars`}
      className={cn('inline-flex items-center gap-0.5', className)}
    >
      {[1, 2, 3, 4, 5].map((value) => (
        <Star
          key={value}
          aria-hidden="true"
          className={cn(
            iconSize,
            value <= rating ? 'fill-amber-400 text-amber-400' : 'text-muted-foreground/40',
          )}
        />
      ))}
    </span>
  )
}
