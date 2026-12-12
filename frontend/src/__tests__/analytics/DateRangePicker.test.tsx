import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { DateRangePicker } from '@/components/charts/DateRangePicker'
import {
  autoInterval,
  clampRange,
  presetToRange,
  rangeLengthDays,
  rangeToPreset,
  toIsoDate,
  utcToday,
} from '@/components/charts/dateRange'

describe('date range presets', () => {
  const today = new Date(2026, 2, 15) // 2026-03-15

  it('produces inclusive ranges ending today', () => {
    expect(presetToRange('7d', today)).toEqual({ from: '2026-03-09', to: '2026-03-15' })
    expect(presetToRange('30d', today)).toEqual({ from: '2026-02-14', to: '2026-03-15' })
    expect(presetToRange('90d', today)).toEqual({ from: '2025-12-16', to: '2026-03-15' })
    expect(presetToRange('12m', today)).toEqual({ from: '2025-03-16', to: '2026-03-15' })
  })

  it('preset lengths match their names and never exceed 366 days', () => {
    expect(rangeLengthDays(presetToRange('7d', today))).toBe(7)
    expect(rangeLengthDays(presetToRange('30d', today))).toBe(30)
    expect(rangeLengthDays(presetToRange('90d', today))).toBe(90)
    expect(rangeLengthDays(presetToRange('12m', today))).toBeLessThanOrEqual(366)
    // leap-year span
    expect(rangeLengthDays(presetToRange('12m', new Date(2028, 2, 1)))).toBeLessThanOrEqual(366)
  })

  it('recognises a preset range', () => {
    expect(rangeToPreset(presetToRange('90d', today), today)).toBe('90d')
    expect(rangeToPreset({ from: '2026-01-01', to: '2026-01-05' }, today)).toBeNull()
  })

  it('clamps custom ranges to 366 days and swaps reversed dates', () => {
    expect(clampRange({ from: '2024-01-01', to: '2026-03-15' })).toEqual({ from: '2025-03-15', to: '2026-03-15' })
    expect(clampRange({ from: '2026-03-10', to: '2026-03-01' })).toEqual({ from: '2026-03-01', to: '2026-03-10' })
    expect(clampRange({ from: 'nope', to: '2026-03-01' })).toBeNull()
  })

  it('auto-picks the interval from the span', () => {
    expect(autoInterval(presetToRange('30d', today))).toBe('day')
    expect(autoInterval(presetToRange('90d', today))).toBe('week')
    expect(autoInterval(presetToRange('12m', today))).toBe('month')
  })
})

describe('DateRangePicker', () => {
  it('emits YYYY-MM-DD ranges for presets and marks the active one', () => {
    const onChange = vi.fn()
    const value = presetToRange('30d')
    render(<DateRangePicker value={value} onChange={onChange} />)

    expect(screen.getByRole('button', { name: 'Last 30 days' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Last 7 days' })).toHaveAttribute('aria-pressed', 'false')

    fireEvent.click(screen.getByRole('button', { name: 'Last 7 days' }))
    expect(onChange).toHaveBeenCalledWith(presetToRange('7d'))
    const arg = onChange.mock.calls[0][0] as { from: string; to: string }
    expect(arg.from).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    expect(arg.to).toBe(toIsoDate(new Date()))

    fireEvent.click(screen.getByRole('button', { name: 'Last 12 months' }))
    expect(onChange).toHaveBeenLastCalledWith(presetToRange('12m'))
  })
})

describe('utcToday', () => {
  it('uses the UTC calendar date, not the local one', () => {
    // 23:30 UTC on Mar 15 is already Mar 16 in UTC+5:30 and still Mar 15 in UTC-8;
    // either way the UTC day is Mar 15.
    const now = new Date(Date.UTC(2026, 2, 15, 23, 30))
    expect(toIsoDate(utcToday(now))).toBe('2026-03-15')
    expect(toIsoDate(utcToday(new Date(Date.UTC(2026, 2, 16, 0, 15))))).toBe('2026-03-16')
  })

  it('shows a UTC hint next to the picker', () => {
    render(<DateRangePicker value={presetToRange('30d')} onChange={vi.fn()} />)
    expect(screen.getByText('Dates in UTC')).toBeInTheDocument()
  })
})
