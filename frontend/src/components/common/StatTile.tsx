import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'
import type { ReactNode } from 'react'

import { GlassCard } from '@/components/common/GlassCard'
import { cn } from '@/lib/utils'

export interface StatTileProps {
  label: string
  value: ReactNode
  /** Percent change vs previous period, e.g. 12.5 → "+12.5%". null/undefined hides it. */
  delta?: number | null
  /** Text after the delta, e.g. "vs previous 30 days". */
  deltaLabel?: string
  /** Set true when a decrease is good (e.g. open bugs). */
  invertDelta?: boolean
  icon?: ReactNode
  className?: string
}

function formatDelta(delta: number): string {
  const rounded = Math.round(delta * 10) / 10
  return `${rounded > 0 ? '+' : ''}${rounded}%`
}

/** KPI tile: label, big value, optional delta badge and icon. */
export function StatTile({ label, value, delta, deltaLabel, invertDelta = false, icon, className }: StatTileProps) {
  const hasDelta = delta !== undefined && delta !== null && Number.isFinite(delta)
  const isUp = hasDelta && delta > 0
  const isDown = hasDelta && delta < 0
  const isGood = invertDelta ? isDown : isUp
  const isBad = invertDelta ? isUp : isDown

  return (
    <GlassCard className={cn('flex flex-col gap-3', className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium text-muted-foreground">{label}</span>
        {icon !== undefined && (
          <span className="flex size-9 items-center justify-center rounded-xl bg-violet-500/10 text-violet-600 dark:text-violet-400 [&_svg]:size-5">
            {icon}
          </span>
        )}
      </div>
      <div className="text-3xl font-bold tracking-tight tabular-nums">{value}</div>
      {hasDelta && (
        <div className="flex items-center gap-1.5 text-xs">
          <span
            className={cn(
              'inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 font-medium tabular-nums',
              isGood && 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400',
              isBad && 'bg-rose-500/10 text-rose-700 dark:text-rose-400',
              !isGood && !isBad && 'bg-muted text-muted-foreground',
            )}
          >
            {isUp && <ArrowUpRight className="size-3" aria-hidden="true" />}
            {isDown && <ArrowDownRight className="size-3" aria-hidden="true" />}
            {!isUp && !isDown && <Minus className="size-3" aria-hidden="true" />}
            {formatDelta(delta)}
          </span>
          {deltaLabel && <span className="text-muted-foreground">{deltaLabel}</span>}
        </div>
      )}
    </GlassCard>
  )
}
