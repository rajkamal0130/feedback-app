import { CalendarRange } from 'lucide-react'
import { useState } from 'react'

import {
  clampRange,
  DATE_RANGE_PRESETS,
  describeRange,
  MAX_RANGE_DAYS,
  presetToRange,
  rangeLengthDays,
  rangeToPreset,
  toIsoDate,
  utcToday,
} from '@/components/charts/dateRange'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'
import type { DateRangeParams } from '@/types'

export interface DateRangePickerProps {
  value: DateRangeParams
  /** Always receives a complete "YYYY-MM-DD" range spanning at most 366 days. */
  onChange: (range: Required<DateRangeParams>) => void
  className?: string
}

/** Preset buttons (7d / 30d / 90d / 12 months) plus a custom from/to range. */
export function DateRangePicker({ value, onChange, className }: DateRangePickerProps) {
  const activePreset = rangeToPreset(value)
  const [open, setOpen] = useState(false)
  const [draftFrom, setDraftFrom] = useState(value.from ?? '')
  const [draftTo, setDraftTo] = useState(value.to ?? '')
  const today = toIsoDate(utcToday())

  const draftDays = rangeLengthDays({ from: draftFrom, to: draftTo })
  const draftValid = clampRange({ from: draftFrom, to: draftTo }) !== null
  const tooLong = draftDays > MAX_RANGE_DAYS

  function handleOpenChange(next: boolean) {
    if (next) {
      setDraftFrom(value.from ?? '')
      setDraftTo(value.to ?? '')
    }
    setOpen(next)
  }

  function applyCustom() {
    const range = clampRange({ from: draftFrom, to: draftTo })
    if (!range) return
    onChange(range)
    setOpen(false)
  }

  return (
    <div className={cn('flex flex-wrap items-center gap-2', className)}>
      <div role="group" aria-label="Date range presets" className="inline-flex flex-wrap gap-1 rounded-lg bg-muted p-1">
        {DATE_RANGE_PRESETS.map((preset) => {
          const active = activePreset === preset.value
          return (
            <Button
              key={preset.value}
              type="button"
              size="sm"
              variant={active ? 'default' : 'ghost'}
              aria-pressed={active}
              className="h-7"
              onClick={() => onChange(presetToRange(preset.value))}
            >
              {preset.label}
            </Button>
          )
        })}
      </div>

      <Popover open={open} onOpenChange={handleOpenChange}>
        <PopoverTrigger asChild>
          <Button type="button" variant={activePreset === null ? 'default' : 'outline'} size="sm" className="h-9">
            <CalendarRange aria-hidden="true" />
            {activePreset === null ? describeRange(value) : 'Custom'}
          </Button>
        </PopoverTrigger>
        <PopoverContent align="end" className="w-72">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              applyCustom()
            }}
          >
            <div className="space-y-1.5">
              <Label htmlFor="date-range-from">From</Label>
              <Input
                id="date-range-from"
                type="date"
                value={draftFrom}
                max={draftTo || today}
                onChange={(e) => setDraftFrom(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="date-range-to">To</Label>
              <Input
                id="date-range-to"
                type="date"
                value={draftTo}
                min={draftFrom || undefined}
                max={today}
                onChange={(e) => setDraftTo(e.target.value)}
              />
            </div>
            {tooLong && (
              <p className="text-xs text-muted-foreground" role="note">
                Ranges are limited to {MAX_RANGE_DAYS} days; the start date will be moved forward.
              </p>
            )}
            <Button type="submit" size="sm" className="w-full" disabled={!draftValid}>
              Apply range
            </Button>
          </form>
        </PopoverContent>
      </Popover>
      <span className="text-xs text-muted-foreground" title="Days are grouped by UTC calendar date">
        Dates in UTC
      </span>
    </div>
  )
}
