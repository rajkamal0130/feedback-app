import type { ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { ChartCard } from '@/components/charts/ChartCard'
import { ChartTooltip } from '@/components/charts/ChartTooltip'
import { AXIS_TICK, CHART_COLORS, formatCount, GRID_STROKE, isAllZero } from '@/components/charts/chartUtils'
import { FEEDBACK_CATEGORIES, FEEDBACK_CATEGORY_LABELS, type ChartPoint, type FeedbackCategory } from '@/types'

export interface CategoryBarChartProps {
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

interface CategoryRow {
  key: string
  name: string
  value: number
}

function isCategory(value: string): value is FeedbackCategory {
  return (FEEDBACK_CATEGORIES as readonly string[]).includes(value)
}

/** Every category (zero-filled), labelled, sorted by count desc. */
function toRows(data: ChartPoint[]): CategoryRow[] {
  const byKey = new Map<string, number>()
  for (const point of data) byKey.set(point.label, (byKey.get(point.label) ?? 0) + point.value)
  const rows: CategoryRow[] = FEEDBACK_CATEGORIES.map((c) => ({
    key: c,
    name: FEEDBACK_CATEGORY_LABELS[c],
    value: byKey.get(c) ?? 0,
  }))
  for (const [key, value] of byKey) {
    if (!isCategory(key)) rows.push({ key, name: key, value })
  }
  return rows.sort((a, b) => b.value - a.value)
}

/** Horizontal bars: feedback count per category. */
export function CategoryBarChart({
  data,
  title = 'By category',
  description = 'Feedback count per category',
  loading = false,
  fetching = false,
  error,
  onRetry,
  className,
}: CategoryBarChartProps) {
  const rows = toRows(data ?? [])
  const empty = !loading && isAllZero(rows.map((r) => r.value))
  const color = CHART_COLORS[0]
  const summary = `${title}: ${rows.map((r) => `${r.name} ${r.value}`).join(', ')}.`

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
      dataTable={{ columns: ['Category', 'Feedback'], rows: rows.map((r) => [r.name, r.value]) }}
      className={className}
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 400, height: 256 }}>
        <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 40, bottom: 0, left: 0 }} barCategoryGap={8}>
          <CartesianGrid horizontal={false} stroke={GRID_STROKE} strokeWidth={1} />
          <XAxis
            type="number"
            allowDecimals={false}
            tickFormatter={(v: number) => formatCount(v)}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: GRID_STROKE }}
            width={112}
          />
          <Tooltip
            cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
            content={({ active, payload }) => {
              const row = payload?.[0]?.payload as CategoryRow | undefined
              return (
                <ChartTooltip
                  active={active}
                  rows={row ? [{ name: row.name, value: formatCount(row.value), color }] : []}
                />
              )
            }}
          />
          <Bar dataKey="value" name="Feedback" fill={color} barSize={20} radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <LabelList
              dataKey="value"
              position="right"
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
