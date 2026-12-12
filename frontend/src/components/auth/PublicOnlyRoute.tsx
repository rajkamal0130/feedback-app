import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { AuthLoadingScreen, getRedirectTarget } from '@/components/auth/ProtectedRoute'
import { useAuth } from '@/hooks/useAuth'

/**
 * For /login and /register: logged-in users are sent to the page they
 * originally requested (`state.from`) or /dashboard.
 */
export function PublicOnlyRoute() {
  const { isAuthenticated, isLoading } = useAuth()
  const location = useLocation()

  if (isLoading) return <AuthLoadingScreen />
  if (isAuthenticated) return <Navigate to={getRedirectTarget(location.state)} replace />

  return <Outlet />
}

export default PublicOnlyRoute
