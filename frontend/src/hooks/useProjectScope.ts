import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

import { useAuth } from '@/hooks/useAuth'
import type { ProjectScope } from '@/types'

export interface ProjectScopeState {
  /** Effective scope. Always 'mine' for non-admins. */
  scope: ProjectScope
  /** Whether the user may switch scope (admins only). */
  canSwitch: boolean
  setScope: (scope: ProjectScope) => void
}

function parseScope(value: string | null): ProjectScope | null {
  return value === 'mine' || value === 'all' ? value : null
}

/**
 * Project scope stored in the `?scope=` search param.
 *
 * Admins default to 'all' when the param is absent; non-admins are always 'mine'
 * regardless of the URL.
 */
export function useProjectScope(): ProjectScopeState {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const isAdmin = user?.is_admin === true
  const scope: ProjectScope = isAdmin ? (parseScope(searchParams.get('scope')) ?? 'all') : 'mine'

  const setScope = useCallback(
    (next: ProjectScope) => {
      setSearchParams(
        (prev) => {
          const params = new URLSearchParams(prev)
          params.set('scope', next)
          return params
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  return { scope, canSwitch: isAdmin, setScope }
}
