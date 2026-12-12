import { m } from 'framer-motion'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface PageWrapperProps {
  children: ReactNode
  /** Page heading rendered above the content. */
  title?: ReactNode
  description?: ReactNode
  /** Right-aligned header actions (buttons etc). */
  actions?: ReactNode
  className?: string
}

/** Fades every page in and provides a consistent header. */
export function PageWrapper({ children, title, description, actions, className }: PageWrapperProps) {
  return (
    <m.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className={cn('flex flex-col gap-6', className)}
    >
      {(title !== undefined || actions !== undefined) && (
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-1">
            {title !== undefined && (
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
            )}
            {description !== undefined && (
              <p className="text-sm text-muted-foreground">{description}</p>
            )}
          </div>
          {actions !== undefined && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </m.div>
  )
}
