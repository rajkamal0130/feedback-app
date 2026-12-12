import { Navigate, Outlet } from 'react-router-dom'

import { AuthLoadingScreen } from '@/components/auth/ProtectedRoute'
import { useAuth } from '@/hooks/useAuth'

/** Renders nested routes only for admins; everyone else goes to /dashboard. */
export function AdminRoute() {
  const { user, isLoading } = useAuth()

  if (isLoading) return <AuthLoadingScreen />
  if (!user) return <Navigate to="/login" replace />
  if (!user.is_admin) return <Navigate to="/dashboard" replace />

  return <Outlet />
}

export default AdminRoute
