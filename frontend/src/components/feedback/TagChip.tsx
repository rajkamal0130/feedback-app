import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'
import type { Tag } from '@/types'

export interface TagChipProps {
  tag: Pick<Tag, 'name' | 'color'>
  className?: string
  /** Optional trailing element (e.g. a remove button). */
  children?: ReactNode
}

/** Small pill with a colored dot for a tag. */
export function TagChip({ tag, className, children }: TagChipProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium',
        className,
      )}
      style={{ borderColor: `${tag.color}55`, backgroundColor: `${tag.color}14` }}
    >
      <span aria-hidden="true" className="size-2 rounded-full" style={{ backgroundColor: tag.color }} />
      {tag.name}
      {children}
    </span>
  )
}
