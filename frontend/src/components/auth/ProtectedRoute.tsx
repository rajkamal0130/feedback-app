import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { useAuth } from '@/hooks/useAuth'

/** Location state passed to /login so it can send the user back afterwards. */
export interface RedirectState {
  from?: string
}

/**
 * Resolve where to send a user after login from router location state.
 * Only same-app absolute paths are accepted; falls back to /dashboard.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function getRedirectTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const from = (state as RedirectState).from
    if (
      typeof from === 'string' &&
      from.startsWith('/') &&
      !from.startsWith('//') &&
      !from.startsWith('/login') &&
      !from.startsWith('/register')
    ) {
      return from
    }
  }
  return '/dashboard'
}

export function AuthLoadingScreen() {
  return (
    <div className="mx-auto w-full max-w-7xl p-6">
      <LoadingSkeleton variant="page" />
    </div>
  )
}

/** Renders nested routes only for authenticated users; otherwise redirects to /login. */
export function ProtectedRoute() {
  const { isAuthenticated, isLoading } = useAuth()
  const location = useLocation()

  if (isLoading) return <AuthLoadingScreen />

  if (!isAuthenticated) {
    const from = `${location.pathname}${location.search}${location.hash}`
    const state: RedirectState = { from }
    return <Navigate to="/login" replace state={state} />
  }

  return <Outlet />
}

export default ProtectedRoute
