import type { ReactNode } from 'react'

import { ChartCard } from '@/components/charts/ChartCard'
import { CHART_COLORS, formatCount, isAllZero } from '@/components/charts/chartUtils'
import type { ChartPoint } from '@/types'

export interface TopTagsListProps {
  data: ChartPoint[] | undefined
  title?: string
  description?: ReactNode
  loading?: boolean
  fetching?: boolean
  /** Query error: renders an inline error with an optional Retry button. */
  error?: unknown
  onRetry?: () => void
  className?: string
}

/** Ranked list of the most-used tags, each with an inline bar scaled to the leader. */
export function TopTagsList({
  data,
  title = 'Top tags',
  description = 'Most used tags in this period',
  loading = false,
  fetching = false,
  error,
  onRetry,
  className,
}: TopTagsListProps) {
  const rows = [...(data ?? [])].filter((r) => r.value > 0).sort((a, b) => b.value - a.value).slice(0, 10)
  const max = rows.reduce((m, r) => Math.max(m, r.value), 0)
  const empty = !loading && (rows.length === 0 || isAllZero(rows.map((r) => r.value)))
  const summary = `${title}: ${rows.map((r) => `${r.label} ${r.value}`).join(', ')}.`

  return (
    <ChartCard
      title={title}
      description={description}
      loading={loading}
      fetching={fetching}
      error={error}
      onRetry={onRetry}
      empty={empty}
      emptyMessage="No tagged feedback in this period yet."
      summary={summary}
      heightClassName="h-auto min-h-64"
      asImage={false}
      className={className}
    >
      <ol className="space-y-3" aria-label={title}>
        {rows.map((r, i) => (
          <li key={r.label} className="grid grid-cols-[1.5rem_1fr_auto] items-center gap-x-3 gap-y-1">
            <span className="text-xs text-muted-foreground tabular-nums">{i + 1}</span>
            <span className="truncate text-sm font-medium">{r.label}</span>
            <span className="text-sm tabular-nums">{formatCount(r.value)}</span>
            <span aria-hidden="true" />
            <div className="col-span-2 h-2 overflow-hidden rounded-full bg-muted" aria-hidden="true">
              <div
                className="h-full rounded-full"
                style={{ width: `${max > 0 ? (r.value / max) * 100 : 0}%`, backgroundColor: CHART_COLORS[0] }}
              />
            </div>
          </li>
        ))}
      </ol>
    </ChartCard>
  )
}
