import { AlertTriangle, BarChart3, RotateCw } from 'lucide-react'
import { useId, type ReactNode } from 'react'

import { GlassCard } from '@/components/common/GlassCard'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { getErrorMessage } from '@/services/api'

export interface ChartDataTable {
  /** Column headers, e.g. ["Category", "Feedback"]. */
  columns: [string, string]
  rows: [string, string | number][]
}

export interface ChartCardProps {
  title: string
  description?: ReactNode
  /** Right-aligned header controls. */
  actions?: ReactNode
  children?: ReactNode
  /** First load: shows a skeleton instead of the chart. */
  loading?: boolean
  /** Background refetch: keeps the previous render at reduced opacity. */
  fetching?: boolean
  /** Query error; when set (and not loading) an inline error replaces the chart. */
  error?: unknown
  /** Retry handler shown as a button next to the error (e.g. the query's refetch). */
  onRetry?: () => void
  /** Nothing to plot (e.g. all values zero). */
  empty?: boolean
  emptyMessage?: string
  /** One-sentence summary read by screen readers in place of the graphic. */
  summary?: string
  /** Accessible table view of the plotted data (visually hidden). */
  dataTable?: ChartDataTable
  /** Expose the plot as a single role="img" (default true). Set false for HTML lists. */
  asImage?: boolean
  /** Plot area height class (default h-64). */
  heightClassName?: string
  className?: string
}

/** Card wrapper giving every chart a title, description, loading and empty state, and a table view. */
export function ChartCard({
  title,
  description,
  actions,
  children,
  loading = false,
  fetching = false,
  error,
  onRetry,
  empty = false,
  emptyMessage = 'No feedback in this period yet.',
  summary,
  dataTable,
  heightClassName = 'h-64',
  asImage = true,
  className,
}: ChartCardProps) {
  const titleId = useId()
  const descId = useId()

  let body: ReactNode
  if (loading) {
    body = (
      <div role="status" aria-live="polite" aria-label={`Loading ${title}`} className={heightClassName}>
        <Skeleton className="size-full rounded-xl" />
      </div>
    )
  } else if (error != null) {
    body = (
      <div
        role="alert"
        className={cn(
          'flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-destructive/40 px-4 text-center text-sm',
          heightClassName,
        )}
      >
        <AlertTriangle className="size-6 text-destructive" aria-hidden="true" />
        <p className="text-destructive">Couldn&apos;t load {title.toLowerCase()}: {getErrorMessage(error)}</p>
        {onRetry && (
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            <RotateCw aria-hidden="true" />
            Retry
          </Button>
        )}
      </div>
    )
  } else if (empty) {
    body = (
      <div
        className={cn(
          'flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed text-center text-sm text-muted-foreground',
          heightClassName,
        )}
      >
        <BarChart3 className="size-6" aria-hidden="true" />
        <p>{emptyMessage}</p>
      </div>
    )
  } else {
    body = (
      <>
        <div
          role={asImage ? 'img' : undefined}
          aria-label={asImage ? (summary ?? title) : undefined}
          className={cn('w-full transition-opacity', heightClassName, fetching && 'opacity-60')}
        >
          {children}
        </div>
        {dataTable && dataTable.rows.length > 0 && (
          <table className="sr-only">
            <caption>{title}</caption>
            <thead>
              <tr>
                <th scope="col">{dataTable.columns[0]}</th>
                <th scope="col">{dataTable.columns[1]}</th>
              </tr>
            </thead>
            <tbody>
              {dataTable.rows.map(([label, value]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  <td>{value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </>
    )
  }

  return (
    <GlassCard hoverable={false} className={cn('flex min-w-0 flex-col gap-4', className)}>
      <section aria-labelledby={titleId} aria-describedby={description !== undefined ? descId : undefined} className="flex flex-col gap-4">
        <header className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-0.5">
            <h2 id={titleId} className="text-base font-semibold">
              {title}
            </h2>
            {description !== undefined && (
              <p id={descId} className="text-sm text-muted-foreground">
                {description}
              </p>
            )}
          </div>
          {actions !== undefined && <div className="flex items-center gap-2">{actions}</div>}
        </header>
        {body}
      </section>
    </GlassCard>
  )
}
