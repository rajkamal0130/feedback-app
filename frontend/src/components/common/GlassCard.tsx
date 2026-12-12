import { m, type HTMLMotionProps } from 'framer-motion'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface GlassCardProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  children?: ReactNode
  /** Lift the card on hover (default true). */
  hoverable?: boolean
  /** Remove default padding (useful for tables / charts that manage their own). */
  noPadding?: boolean
}

/** Frosted-glass card with fade-in and hover elevation. */
export function GlassCard({
  children,
  className,
  hoverable = true,
  noPadding = false,
  ...props
}: GlassCardProps) {
  return (
    <m.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      whileHover={hoverable ? { y: -4, scale: 1.01 } : undefined}
      className={cn(
        'rounded-2xl border border-white/40 bg-white/70 text-card-foreground shadow-lg shadow-violet-500/5 backdrop-blur-lg transition-shadow dark:border-white/10 dark:bg-white/5',
        hoverable && 'hover:shadow-xl hover:shadow-violet-500/10',
        !noPadding && 'p-6',
        className,
      )}
      {...props}
    >
      {children}
    </m.div>
  )
}
