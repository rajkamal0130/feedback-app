import type { ReactNode } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { ChartCard } from '@/components/charts/ChartCard'
import { ChartTooltip } from '@/components/charts/ChartTooltip'
import {
  AXIS_TICK,
  CHART_COLORS,
  formatCount,
  formatTrendLabel,
  formatTrendTick,
  GRID_STROKE,
  isAllZero,
} from '@/components/charts/chartUtils'
import type { TrendInterval, TrendPoint } from '@/types'

export interface VolumeLineChartProps {
  data: TrendPoint[] | undefined
  interval: TrendInterval
  title?: string
  description?: ReactNode
  /** Series name used in tooltip and summary, e.g. "Feedback" or "Signups". */
  seriesName?: string
  actions?: ReactNode
  loading?: boolean
  fetching?: boolean
  /** Query error: renders an inline error with an optional Retry button. */
  error?: unknown
  onRetry?: () => void
  emptyMessage?: string
  color?: string
  className?: string
}

/** Single-series area chart of counts over time (zero-filled TrendPoint[]). */
export function VolumeLineChart({
  data,
  interval,
  title = 'Feedback volume',
  description,
  seriesName = 'Feedback',
  actions,
  loading = false,
  fetching = false,
  error,
  onRetry,
  emptyMessage,
  color = CHART_COLORS[0],
  className,
}: VolumeLineChartProps) {
  const points = data ?? []
  const empty = !loading && (points.length === 0 || isAllZero(points.map((p) => p.count)))

  let summary: string | undefined
  if (points.length > 0) {
    const total = points.reduce((sum, p) => sum + p.count, 0)
    const peak = points.reduce((max, p) => (p.count > max.count ? p : max), points[0])
    summary = `${title}: ${formatCount(total)} ${seriesName.toLowerCase()} per ${interval} from ${formatTrendLabel(
      points[0].date,
      interval,
    )} to ${formatTrendLabel(points[points.length - 1].date, interval)}. Peak of ${formatCount(peak.count)} on ${formatTrendLabel(
      peak.date,
      interval,
    )}.`
  }

  return (
    <ChartCard
      title={title}
      description={description}
      actions={actions}
      loading={loading}
      fetching={fetching}
      error={error}
      onRetry={onRetry}
      empty={empty}
      emptyMessage={emptyMessage}
      summary={summary}
      dataTable={{
        columns: ['Date', seriesName],
        rows: points.map((p) => [formatTrendLabel(p.date, interval), p.count]),
      }}
      className={className}
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height: 256 }}>
        <AreaChart data={points} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID_STROKE} strokeWidth={1} />
          <XAxis
            dataKey="date"
            tickFormatter={(d: string) => formatTrendTick(d, interval)}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: GRID_STROKE }}
            minTickGap={24}
          />
          <YAxis
            allowDecimals={false}
            tickFormatter={(v: number) => formatCount(v)}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={40}
          />
          <Tooltip
            cursor={{ stroke: 'var(--muted-foreground)', strokeWidth: 1 }}
            content={({ active, payload, label }) => (
              <ChartTooltip
                active={active}
                title={label !== undefined ? formatTrendLabel(String(label), interval) : undefined}
                rows={(payload ?? []).map((entry) => ({
                  name: seriesName,
                  value: formatCount(Number(entry.value ?? 0)),
                  color,
                }))}
              />
            )}
          />
          <Area
            type="monotone"
            dataKey="count"
            name={seriesName}
            stroke={color}
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
            fill={color}
            fillOpacity={0.1}
            dot={false}
            activeDot={{ r: 4, fill: color, stroke: 'var(--card)', strokeWidth: 2 }}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}
