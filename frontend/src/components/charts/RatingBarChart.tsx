import type { ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { ChartCard } from '@/components/charts/ChartCard'
import { ChartTooltip } from '@/components/charts/ChartTooltip'
import { AXIS_TICK, CHART_COLORS, formatCount, GRID_STROKE, isAllZero } from '@/components/charts/chartUtils'
import type { ChartPoint } from '@/types'

export interface RatingBarChartProps {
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

interface RatingRow {
  rating: number
  name: string
  value: number
}

/** Ratings 1..5 (zero-filled), labelled "1★".."5★". Labels like "3", "3.0" or "3★" are accepted. */
function toRows(data: ChartPoint[]): RatingRow[] {
  const counts = new Map<number, number>()
  for (const point of data) {
    const n = Math.round(Number.parseFloat(point.label))
    if (n >= 1 && n <= 5) counts.set(n, (counts.get(n) ?? 0) + point.value)
  }
  return [1, 2, 3, 4, 5].map((n) => ({ rating: n, name: `${n}★`, value: counts.get(n) ?? 0 }))
}

/** Columns: feedback count per star rating. */
export function RatingBarChart({
  data,
  title = 'Ratings',
  description = 'Feedback count per star rating',
  loading = false,
  fetching = false,
  error,
  onRetry,
  className,
}: RatingBarChartProps) {
  const rows = toRows(data ?? [])
  const empty = !loading && isAllZero(rows.map((r) => r.value))
  const color = CHART_COLORS[0]
  const summary = `${title}: ${rows.map((r) => `${r.rating} star ${r.value}`).join(', ')}.`

  return (
    <ChartCard
      title={title}
      description={description}
      loading={loading}
      fetching={fetching}
      error={error}
      onRetry={onRetry}
      empty={empty}
      emptyMessage="No rated feedback in this period yet."
      summary={summary}
      dataTable={{ columns: ['Rating', 'Feedback'], rows: rows.map((r) => [`${r.rating} star`, r.value]) }}
      className={className}
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 400, height: 256 }}>
        <BarChart data={rows} margin={{ top: 20, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID_STROKE} strokeWidth={1} />
          <XAxis dataKey="name" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: GRID_STROKE }} />
          <YAxis
            allowDecimals={false}
            tickFormatter={(v: number) => formatCount(v)}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={40}
          />
          <Tooltip
            cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
            content={({ active, payload }) => {
              const row = payload?.[0]?.payload as RatingRow | undefined
              return (
                <ChartTooltip
                  active={active}
                  rows={row ? [{ name: `${row.rating} star`, value: formatCount(row.value), color }] : []}
                />
              )
            }}
          />
          <Bar dataKey="value" name="Feedback" fill={color} barSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false}>
            <LabelList
              dataKey="value"
              position="top"
              fill="var(--foreground)"
              fontSize={12}
              formatter={(v) => formatCount(Number(v ?? 0))}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}
