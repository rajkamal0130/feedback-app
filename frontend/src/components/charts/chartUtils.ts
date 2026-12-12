import { format, parseISO } from 'date-fns'

import type { TrendInterval } from '@/types'

/**
 * Categorical chart colours, in fixed order (never cycled). They resolve to the
 * theme's --chart-N variables so every chart follows light / dark mode.
 */
export const CHART_COLORS = [
  'var(--chart-1)',
  'var(--chart-2)',
  'var(--chart-3)',
  'var(--chart-4)',
  'var(--chart-5)',
] as const

/** Neutral series colour for a 6th "folded" slot (e.g. Closed status). */
export const CHART_NEUTRAL = 'var(--muted-foreground)'

/** Recessive axis tick style (text tokens, never series colours). */
export const AXIS_TICK = { fill: 'var(--muted-foreground)', fontSize: 12 } as const

/** Hairline, solid, one step off the surface. */
export const GRID_STROKE = 'var(--border)'

const compactFormatter = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
const fullFormatter = new Intl.NumberFormat('en-US')

/** Full numbers under 10,000, compact above (1,284 / 12.9K). */
export function formatCount(value: number): string {
  return Math.abs(value) >= 10_000 ? compactFormatter.format(value) : fullFormatter.format(value)
}

/** Axis tick label for a "YYYY-MM-DD" bucket date. */
export function formatTrendTick(date: string, interval: TrendInterval): string {
  const d = parseISO(date)
  if (Number.isNaN(d.getTime())) return date
  if (interval === 'month') return format(d, 'MMM yyyy')
  return format(d, 'MMM d')
}

/** Long label for tooltips / table views. */
export function formatTrendLabel(date: string, interval: TrendInterval): string {
  const d = parseISO(date)
  if (Number.isNaN(d.getTime())) return date
  if (interval === 'month') return format(d, 'MMMM yyyy')
  if (interval === 'week') return `Week of ${format(d, 'MMM d, yyyy')}`
  return format(d, 'EEE, MMM d, yyyy')
}

/** True when there is nothing to plot. */
export function isAllZero(values: readonly number[]): boolean {
  return values.every((v) => v === 0)
}
