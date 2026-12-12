import type { ReactNode } from 'react'

import { Label } from '@/components/ui/label'

export interface FormFieldProps {
  id: string
  label: ReactNode
  error?: string
  hint?: ReactNode
  children: ReactNode
}

/** Label + control + validation message, used by the auth/account/project forms. */
export function FormField({ id, label, error, hint, children }: FormFieldProps) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint !== undefined && error === undefined && <p className="text-xs text-muted-foreground">{hint}</p>}
      {error !== undefined && (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

/** Server-side error banner shown at the top of a form. */
export function FormError({ message }: { message: string | null }) {
  if (!message) return null
  return (
    <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
      {message}
    </div>
  )
}
