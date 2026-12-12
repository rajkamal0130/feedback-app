import { m, type HTMLMotionProps } from 'framer-motion'
import { Loader2 } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

type GradientButtonSize = 'sm' | 'md' | 'lg'

export interface GradientButtonProps extends Omit<HTMLMotionProps<'button'>, 'children'> {
  children?: ReactNode
  size?: GradientButtonSize
  /** Shows a spinner and disables the button. */
  loading?: boolean
  fullWidth?: boolean
}

const sizeClasses: Record<GradientButtonSize, string> = {
  sm: 'h-8 px-4 text-sm',
  md: 'h-10 px-6 text-sm',
  lg: 'h-12 px-8 text-base',
}

/** Primary call-to-action button with violet→pink gradient and hover/tap motion. */
export function GradientButton({
  children,
  className,
  size = 'md',
  loading = false,
  fullWidth = false,
  disabled,
  type = 'button',
  ...props
}: GradientButtonProps) {
  const isDisabled = disabled === true || loading
  return (
    <m.button
      type={type}
      whileHover={isDisabled ? undefined : { scale: 1.02, y: -2 }}
      whileTap={isDisabled ? undefined : { scale: 0.98 }}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-full bg-gradient-to-r from-violet-600 to-pink-500 font-semibold text-white shadow-md shadow-violet-500/20 transition-shadow outline-none hover:shadow-lg hover:shadow-violet-500/30 focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-60',
        sizeClasses[size],
        fullWidth && 'w-full',
        className,
      )}
      {...props}
    >
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
      {children}
    </m.button>
  )
}
