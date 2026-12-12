import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export type LoadingSkeletonVariant = 'page' | 'list' | 'table' | 'cards' | 'stats' | 'chart'

export interface LoadingSkeletonProps {
  variant?: LoadingSkeletonVariant
  /** Number of rows/cards (default depends on variant). */
  count?: number
  className?: string
}

function StatsSkeleton({ count }: { count: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="space-y-3 rounded-2xl border p-6">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-3 w-20" />
        </div>
      ))}
    </div>
  )
}

function ListSkeleton({ count }: { count: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex items-center gap-4 rounded-xl border p-4">
          <Skeleton className="size-10 rounded-full" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3 w-2/3" />
          </div>
        </div>
      ))}
    </div>
  )
}

function TableSkeleton({ count }: { count: number }) {
  return (
    <div className="overflow-hidden rounded-xl border">
      <div className="border-b bg-muted/40 p-3">
        <Skeleton className="h-4 w-1/4" />
      </div>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex items-center gap-4 border-b p-3 last:border-b-0">
          <Skeleton className="h-4 w-2/5" />
          <Skeleton className="h-4 w-1/6" />
          <Skeleton className="h-4 w-1/6" />
          <Skeleton className="ml-auto h-4 w-16" />
        </div>
      ))}
    </div>
  )
}

function CardsSkeleton({ count }: { count: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="space-y-3 rounded-2xl border p-6">
          <Skeleton className="h-5 w-1/2" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-4/5" />
          <Skeleton className="h-8 w-24" />
        </div>
      ))}
    </div>
  )
}

function ChartSkeleton() {
  return (
    <div className="space-y-4 rounded-2xl border p-6">
      <Skeleton className="h-5 w-40" />
      <Skeleton className="h-64 w-full" />
    </div>
  )
}

/** Skeleton placeholders for common loading layouts. */
export function LoadingSkeleton({ variant = 'list', count, className }: LoadingSkeletonProps) {
  let content
  switch (variant) {
    case 'stats':
      content = <StatsSkeleton count={count ?? 4} />
      break
    case 'table':
      content = <TableSkeleton count={count ?? 8} />
      break
    case 'cards':
      content = <CardsSkeleton count={count ?? 6} />
      break
    case 'chart':
      content = <ChartSkeleton />
      break
    case 'page':
      content = (
        <div className="space-y-6">
          <Skeleton className="h-8 w-48" />
          <StatsSkeleton count={4} />
          <ChartSkeleton />
        </div>
      )
      break
    case 'list':
    default:
      content = <ListSkeleton count={count ?? 5} />
  }
  return (
    <div className={cn('w-full', className)} role="status" aria-live="polite" aria-label="Loading">
      {content}
    </div>
  )
}
