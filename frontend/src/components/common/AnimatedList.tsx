import { m, type Variants } from 'framer-motion'
import { Children, isValidElement, type ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface AnimatedListProps {
  children: ReactNode
  className?: string
  itemClassName?: string
  /** Delay between items in seconds (default 0.06). */
  stagger?: number
}

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 12 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.25, ease: 'easeOut' } },
}

/**
 * Staggered fade-in list. Give each child a stable `key` — it is reused as
 * the wrapper key so items animate correctly when the list changes.
 */
export function AnimatedList({ children, className, itemClassName, stagger = 0.06 }: AnimatedListProps) {
  const containerVariants: Variants = {
    hidden: {},
    visible: { transition: { staggerChildren: stagger } },
  }

  return (
    <m.div
      initial="hidden"
      animate="visible"
      variants={containerVariants}
      className={cn('flex flex-col gap-3', className)}
    >
      {Children.toArray(children).map((child, index) => {
        const key = isValidElement(child) && child.key !== null ? child.key : index
        return (
          <m.div key={key} variants={itemVariants} className={itemClassName}>
            {child}
          </m.div>
        )
      })}
    </m.div>
  )
}
