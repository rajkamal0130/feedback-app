import { formatDistanceToNow } from 'date-fns'
import type { KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { CategoryBadge } from '@/components/feedback/CategoryBadge'
import { RatingStars } from '@/components/feedback/RatingStars'
import { StatusBadge } from '@/components/feedback/StatusBadge'
import { TagChip } from '@/components/feedback/TagChip'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { cn } from '@/lib/utils'
import type { Feedback } from '@/types'

export interface FeedbackTableProps {
  items: Feedback[]
  /** Dim the table while a new page/filter result is loading. */
  isFetching?: boolean
  className?: string
}

function snippet(text: string, max = 90): string {
  const single = text.replace(/\s+/g, ' ').trim()
  return single.length > max ? `${single.slice(0, max)}…` : single
}

/** Feedback inbox table. Clicking a row opens the detail page. */
export function FeedbackTable({ items, isFetching = false, className }: FeedbackTableProps) {
  const navigate = useNavigate()

  const open = (id: number) => navigate(`/feedback/${id}`)
  const onKeyDown = (event: KeyboardEvent<HTMLTableRowElement>, id: number) => {
    if (event.key === 'Enter' && event.target === event.currentTarget) open(id)
  }

  return (
    <div
      className={cn(
        'overflow-hidden rounded-xl border bg-card transition-opacity',
        isFetching && 'opacity-60',
        className,
      )}
      aria-busy={isFetching || undefined}
    >
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="min-w-64">Feedback</TableHead>
            <TableHead>Category</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Rating</TableHead>
            <TableHead>Tags</TableHead>
            <TableHead className="text-right">Created</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {items.map((item) => (
            <TableRow
              key={item.id}
              tabIndex={0}
              onClick={() => open(item.id)}
              onKeyDown={(e) => onKeyDown(e, item.id)}
              className="cursor-pointer focus-visible:bg-muted/50 focus-visible:outline-none"
            >
              <TableCell className="max-w-md whitespace-normal">
                <Link
                  to={`/feedback/${item.id}`}
                  onClick={(e) => e.stopPropagation()}
                  className="line-clamp-1 font-medium hover:underline"
                >
                  {item.title}
                </Link>
                <p className="line-clamp-1 text-xs text-muted-foreground">{snippet(item.message)}</p>
              </TableCell>
              <TableCell>
                <CategoryBadge category={item.category} />
              </TableCell>
              <TableCell>
                <StatusBadge status={item.status} />
              </TableCell>
              <TableCell>
                <RatingStars rating={item.rating} />
              </TableCell>
              <TableCell className="whitespace-normal">
                <div className="flex max-w-48 flex-wrap gap-1">
                  {item.tags.length === 0 ? (
                    <span className="text-xs text-muted-foreground">—</span>
                  ) : (
                    item.tags.map((tag) => <TagChip key={tag.id} tag={tag} />)
                  )}
                </div>
              </TableCell>
              <TableCell className="text-right text-xs text-muted-foreground">
                <time dateTime={item.created_at} title={new Date(item.created_at).toLocaleString()}>
                  {formatDistanceToNow(new Date(item.created_at), { addSuffix: true })}
                </time>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
