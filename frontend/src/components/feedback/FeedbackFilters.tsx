import { Search, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { hasActiveFilters } from '@/components/feedback/filterUtils'
import { cn } from '@/lib/utils'
import {
  FEEDBACK_CATEGORIES,
  FEEDBACK_CATEGORY_LABELS,
  FEEDBACK_STATUSES,
  FEEDBACK_STATUS_LABELS,
  type FeedbackCategory,
  type FeedbackFilters as FeedbackFiltersValue,
  type FeedbackStatus,
  type Tag,
} from '@/types'

const ALL = 'all'
export const SEARCH_DEBOUNCE_MS = 300

export interface FeedbackFiltersProps {
  value: FeedbackFiltersValue
  /** Called with the full new filter set (page reset to 1 on every change). */
  onChange: (filters: FeedbackFiltersValue) => void
  tags?: Tag[]
  className?: string
}

/** Inbox filter bar: status, category, rating, tag, date range and debounced search. */
export function FeedbackFilters({ value, onChange, tags = [], className }: FeedbackFiltersProps) {
  const [search, setSearch] = useState(value.q ?? '')
  const [syncedQ, setSyncedQ] = useState(value.q ?? '')

  // Keep the input in sync when q changes from outside (URL navigation, clear).
  const externalQ = value.q ?? ''
  if (externalQ !== syncedQ) {
    setSyncedQ(externalQ)
    setSearch(externalQ)
  }

  const latest = useRef({ value, onChange })
  useEffect(() => {
    latest.current = { value, onChange }
  })

  useEffect(() => {
    const trimmed = search.trim()
    if (trimmed === (latest.current.value.q ?? '')) return
    const timer = window.setTimeout(() => {
      const { value: current, onChange: emit } = latest.current
      emit({ ...current, q: trimmed || undefined, page: 1 })
    }, SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
  }, [search])

  const update = (patch: Partial<FeedbackFiltersValue>) => {
    onChange({ ...value, ...patch, page: 1 })
  }

  const clearAll = () => {
    setSearch('')
    onChange({ page: 1, page_size: value.page_size })
  }

  const active = hasActiveFilters(value) || search.trim() !== ''

  return (
    <div className={cn('flex flex-col gap-3', className)}>
      <div className="relative">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          type="search"
          aria-label="Search feedback"
          placeholder="Search title or message…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
          maxLength={200}
        />
      </div>

      <div className="flex flex-wrap items-end gap-2">
        <Select
          value={value.status ?? ALL}
          onValueChange={(v) => update({ status: v === ALL ? undefined : (v as FeedbackStatus) })}
        >
          <SelectTrigger size="sm" aria-label="Filter by status" className="min-w-36">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All statuses</SelectItem>
            {FEEDBACK_STATUSES.map((s) => (
              <SelectItem key={s} value={s}>
                {FEEDBACK_STATUS_LABELS[s]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={value.category ?? ALL}
          onValueChange={(v) =>
            update({ category: v === ALL ? undefined : (v as FeedbackCategory) })
          }
        >
          <SelectTrigger size="sm" aria-label="Filter by category" className="min-w-40">
            <SelectValue placeholder="Category" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All categories</SelectItem>
            {FEEDBACK_CATEGORIES.map((c) => (
              <SelectItem key={c} value={c}>
                {FEEDBACK_CATEGORY_LABELS[c]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={value.rating ? String(value.rating) : ALL}
          onValueChange={(v) => update({ rating: v === ALL ? undefined : Number(v) })}
        >
          <SelectTrigger size="sm" aria-label="Filter by rating" className="min-w-32">
            <SelectValue placeholder="Rating" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Any rating</SelectItem>
            {[5, 4, 3, 2, 1].map((r) => (
              <SelectItem key={r} value={String(r)}>
                {r} star{r > 1 ? 's' : ''}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={value.tag_id ? String(value.tag_id) : ALL}
          onValueChange={(v) => update({ tag_id: v === ALL ? undefined : Number(v) })}
          disabled={tags.length === 0}
        >
          <SelectTrigger size="sm" aria-label="Filter by tag" className="min-w-32">
            <SelectValue placeholder="Tag" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All tags</SelectItem>
            {tags.map((t) => (
              <SelectItem key={t.id} value={String(t.id)}>
                <span
                  aria-hidden="true"
                  className="size-2.5 rounded-full"
                  style={{ backgroundColor: t.color }}
                />
                {t.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <div className="flex items-center gap-1.5">
          <Label htmlFor="feedback-filter-from" className="text-xs text-muted-foreground">
            From
          </Label>
          <Input
            id="feedback-filter-from"
            type="date"
            value={value.from ?? ''}
            max={value.to}
            onChange={(e) => update({ from: e.target.value || undefined })}
            className="h-8 w-auto"
          />
        </div>
        <div className="flex items-center gap-1.5">
          <Label htmlFor="feedback-filter-to" className="text-xs text-muted-foreground">
            To
          </Label>
          <Input
            id="feedback-filter-to"
            type="date"
            value={value.to ?? ''}
            min={value.from}
            onChange={(e) => update({ to: e.target.value || undefined })}
            className="h-8 w-auto"
          />
        </div>
        <span className="text-xs text-muted-foreground" title="Date filters use UTC calendar days">
          Dates in UTC
        </span>

        {active && (
          <Button variant="ghost" size="sm" onClick={clearAll}>
            <X aria-hidden="true" />
            Clear filters
          </Button>
        )}
      </div>
    </div>
  )
}
