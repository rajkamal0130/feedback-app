import type { ReactNode } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'

import { ChartCard } from '@/components/charts/ChartCard'
import { ChartTooltip } from '@/components/charts/ChartTooltip'
import { CHART_COLORS, CHART_NEUTRAL, formatCount, isAllZero } from '@/components/charts/chartUtils'
import { FEEDBACK_STATUSES, FEEDBACK_STATUS_LABELS, type ChartPoint, type FeedbackStatus } from '@/types'

/** Colour follows the status (entity), never its rank. Closed folds into neutral. */
const STATUS_COLORS: Record<FeedbackStatus, string> = {
  new: CHART_COLORS[0],
  under_review: CHART_COLORS[4],
  planned: CHART_COLORS[1],
  in_progress: CHART_COLORS[2],
  done: CHART_COLORS[3],
  closed: CHART_NEUTRAL,
}

export interface StatusDonutChartProps {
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

interface StatusRow {
  key: FeedbackStatus
  name: string
  value: number
  color: string
}

function toRows(data: ChartPoint[]): StatusRow[] {
  const counts = new Map<string, number>()
  for (const point of data) counts.set(point.label, (counts.get(point.label) ?? 0) + point.value)
  return FEEDBACK_STATUSES.map((s) => ({
    key: s,
    name: FEEDBACK_STATUS_LABELS[s],
    value: counts.get(s) ?? 0,
    color: STATUS_COLORS[s],
  }))
}

function pct(value: number, total: number): string {
  return total > 0 ? `${Math.round((value / total) * 100)}%` : '0%'
}

/** Donut of feedback by status, with a legend carrying counts and shares. */
export function StatusDonutChart({
  data,
  title = 'By status',
  description = 'Where feedback sits in your workflow',
  loading = false,
  fetching = false,
  error,
  onRetry,
  className,
}: StatusDonutChartProps) {
  const rows = toRows(data ?? [])
  const total = rows.reduce((sum, r) => sum + r.value, 0)
  const empty = !loading && isAllZero(rows.map((r) => r.value))
  const visible = rows.filter((r) => r.value > 0)
  const summary = `${title}: ${rows.map((r) => `${r.name} ${r.value} (${pct(r.value, total)})`).join(', ')}.`

  return (
    <ChartCard
      title={title}
      description={description}
      loading={loading}
      fetching={fetching}
      error={error}
      onRetry={onRetry}
      empty={empty}
      summary={summary}
      dataTable={{ columns: ['Status', 'Feedback'], rows: rows.map((r) => [r.name, r.value]) }}
      heightClassName="h-auto min-h-64"
      className={className}
    >
      <div className="flex flex-col items-center gap-4 sm:flex-row">
        <div className="relative h-52 w-full sm:w-1/2">
          <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 208, height: 208 }}>
            <PieChart>
              <Tooltip
                content={({ active, payload }) => {
                  const row = payload?.[0]?.payload as StatusRow | undefined
                  return (
                    <ChartTooltip
                      active={active}
                      rows={
                        row
                          ? [{ name: row.name, value: `${formatCount(row.value)} (${pct(row.value, total)})`, color: row.color }]
                          : []
                      }
                    />
                  )
                }}
              />
              <Pie
                data={visible}
                dataKey="value"
                nameKey="name"
                innerRadius="62%"
                outerRadius="92%"
                stroke="var(--card)"
                strokeWidth={2}
                isAnimationActive={false}
              >
                {visible.map((r) => (
                  <Cell key={r.key} fill={r.color} />
                ))}
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center" aria-hidden="true">
            <span className="text-2xl font-semibold">{formatCount(total)}</span>
            <span className="text-xs text-muted-foreground">total</span>
          </div>
        </div>
        <ul className="w-full space-y-1.5 text-sm sm:w-1/2" aria-label={`${title} legend`}>
          {rows.map((r) => (
            <li key={r.key} className="flex items-center gap-2">
              <span aria-hidden="true" className="size-2.5 shrink-0 rounded-sm" style={{ backgroundColor: r.color }} />
              <span className="flex-1 truncate">{r.name}</span>
              <span className="font-medium tabular-nums">{formatCount(r.value)}</span>
              <span className="w-10 text-right text-xs text-muted-foreground tabular-nums">{pct(r.value, total)}</span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  )
}
