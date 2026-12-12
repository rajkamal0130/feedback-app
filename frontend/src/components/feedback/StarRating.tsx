import { Star } from 'lucide-react'
import { useState, type KeyboardEvent } from 'react'

import { cn } from '@/lib/utils'

export interface StarRatingProps {
  value: number | null
  onChange: (value: number | null) => void
  /** Accessible label for the radio group. */
  label?: string
  disabled?: boolean
  className?: string
}

const STARS = [1, 2, 3, 4, 5] as const

/**
 * Interactive 1–5 star input (radio-group semantics).
 * Arrow keys change the value, Delete/Backspace/0 clears it, and clicking the
 * currently-selected star clears it too.
 */
export function StarRating({ value, onChange, label = 'Rating', disabled = false, className }: StarRatingProps) {
  const [hover, setHover] = useState<number | null>(null)
  const display = hover ?? value ?? 0

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (disabled) return
    const current = value ?? 0
    let next: number | null | undefined
    switch (event.key) {
      case 'ArrowRight':
      case 'ArrowUp':
        next = Math.min(5, current + 1)
        break
      case 'ArrowLeft':
      case 'ArrowDown':
        next = current <= 1 ? null : current - 1
        break
      case 'Home':
        next = 1
        break
      case 'End':
        next = 5
        break
      case 'Delete':
      case 'Backspace':
      case '0':
        next = null
        break
      default:
        if (/^[1-5]$/.test(event.key)) next = Number(event.key)
    }
    if (next !== undefined) {
      event.preventDefault()
      onChange(next)
    }
  }

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <div
        role="radiogroup"
        aria-label={label}
        tabIndex={disabled ? -1 : 0}
        onKeyDown={handleKeyDown}
        onMouseLeave={() => setHover(null)}
        className="inline-flex items-center gap-1 rounded-md outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
      >
        {STARS.map((star) => (
          <button
            key={star}
            type="button"
            role="radio"
            aria-checked={value === star}
            aria-label={`${star} star${star > 1 ? 's' : ''}`}
            tabIndex={-1}
            disabled={disabled}
            onMouseEnter={() => setHover(star)}
            onClick={() => onChange(value === star ? null : star)}
            className="rounded p-0.5 transition-transform hover:scale-110 disabled:cursor-not-allowed"
          >
            <Star
              aria-hidden="true"
              className={cn(
                'size-7 transition-colors',
                star <= display ? 'fill-amber-400 text-amber-400' : 'text-muted-foreground/40',
              )}
            />
          </button>
        ))}
      </div>
      {value !== null && !disabled && (
        <button
          type="button"
          onClick={() => onChange(null)}
          className="text-xs text-muted-foreground underline-offset-4 hover:underline"
        >
          Clear
        </button>
      )}
    </div>
  )
}
