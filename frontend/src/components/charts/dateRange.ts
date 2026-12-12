import { addDays, differenceInCalendarDays, format, isValid, parseISO, subDays, subMonths } from 'date-fns'

import type { DateRangeParams, TrendInterval } from '@/types'

export type DateRangePreset = '7d' | '30d' | '90d' | '12m'

export const DATE_RANGE_PRESETS: readonly { value: DateRangePreset; label: string }[] = [
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
  { value: '12m', label: 'Last 12 months' },
] as const

export const DEFAULT_PRESET: DateRangePreset = '30d'

/** Maximum inclusive span (in days) a range may cover. */
export const MAX_RANGE_DAYS = 366

export const DATE_FORMAT = 'yyyy-MM-dd'

export function toIsoDate(date: Date): string {
  return format(date, DATE_FORMAT)
}

export function parseIsoDate(value: string | null | undefined): Date | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null
  const d = parseISO(value)
  return isValid(d) ? d : null
}

/**
 * Today's calendar date in UTC, as a local-midnight Date (so date-fns arithmetic and
 * `toIsoDate` operate on the UTC day). The backend buckets feedback by UTC day and
 * defaults its ranges to the UTC "today", so presets use the same reference.
 */
export function utcToday(now: Date = new Date()): Date {
  return new Date(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())
}

/** Inclusive range for a preset, ending today (UTC). */
export function presetToRange(preset: DateRangePreset, today: Date = utcToday()): Required<DateRangeParams> {
  const to = toIsoDate(today)
  switch (preset) {
    case '7d':
      return { from: toIsoDate(subDays(today, 6)), to }
    case '30d':
      return { from: toIsoDate(subDays(today, 29)), to }
    case '90d':
      return { from: toIsoDate(subDays(today, 89)), to }
    case '12m':
      return { from: toIsoDate(addDays(subMonths(today, 12), 1)), to }
  }
}

/** Which preset (if any) a range corresponds to, relative to today (UTC). */
export function rangeToPreset(range: DateRangeParams, today: Date = utcToday()): DateRangePreset | null {
  for (const { value } of DATE_RANGE_PRESETS) {
    const r = presetToRange(value, today)
    if (r.from === range.from && r.to === range.to) return value
  }
  return null
}

/** Inclusive number of days in a range (0 when invalid). */
export function rangeLengthDays(range: DateRangeParams): number {
  const from = parseIsoDate(range.from)
  const to = parseIsoDate(range.to)
  if (!from || !to) return 0
  return differenceInCalendarDays(to, from) + 1
}

/**
 * Normalise a custom range: swap reversed dates and cap the span at
 * MAX_RANGE_DAYS by moving `from` forward. Returns null when invalid.
 */
export function clampRange(range: DateRangeParams): Required<DateRangeParams> | null {
  let from = parseIsoDate(range.from)
  let to = parseIsoDate(range.to)
  if (!from || !to) return null
  if (from > to) [from, to] = [to, from]
  if (differenceInCalendarDays(to, from) + 1 > MAX_RANGE_DAYS) {
    from = subDays(to, MAX_RANGE_DAYS - 1)
  }
  return { from: toIsoDate(from), to: toIsoDate(to) }
}

/** Auto interval: day ≤ 31 days, week ≤ 120 days, else month. */
export function autoInterval(range: DateRangeParams): TrendInterval {
  const days = rangeLengthDays(range)
  if (days <= 31) return 'day'
  if (days <= 120) return 'week'
  return 'month'
}

/** Human readable "Mar 1 – Mar 30, 2026". */
export function describeRange(range: DateRangeParams): string {
  const from = parseIsoDate(range.from)
  const to = parseIsoDate(range.to)
  if (!from || !to) return 'All time'
  const sameYear = from.getFullYear() === to.getFullYear()
  return `${format(from, sameYear ? 'MMM d' : 'MMM d, yyyy')} – ${format(to, 'MMM d, yyyy')}`
}
