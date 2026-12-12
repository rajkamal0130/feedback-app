import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AdminRoute } from '@/components/auth/AdminRoute'
import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { PublicOnlyRoute } from '@/components/auth/PublicOnlyRoute'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { useAuth } from '@/hooks/useAuth'

// Pages are lazy-loaded (route-level code splitting). Each page file must keep
// a DEFAULT export so these imports keep working when Phase 2 replaces them.
const LoginPage = lazy(() => import('@/pages/LoginPage'))
const RegisterPage = lazy(() => import('@/pages/RegisterPage'))
const PublicFeedbackPage = lazy(() => import('@/pages/PublicFeedbackPage'))
const DashboardPage = lazy(() => import('@/pages/DashboardPage'))
const ProjectsPage = lazy(() => import('@/pages/ProjectsPage'))
const NewProjectPage = lazy(() => import('@/pages/NewProjectPage'))
const ProjectSettingsPage = lazy(() => import('@/pages/ProjectSettingsPage'))
const FeedbackInboxPage = lazy(() => import('@/pages/FeedbackInboxPage'))
const ProjectAnalyticsPage = lazy(() => import('@/pages/ProjectAnalyticsPage'))
const FeedbackDetailPage = lazy(() => import('@/pages/FeedbackDetailPage'))
const ProfilePage = lazy(() => import('@/pages/ProfilePage'))
const SettingsPage = lazy(() => import('@/pages/SettingsPage'))
const AdminDashboardPage = lazy(() => import('@/pages/AdminDashboardPage'))
const AdminUsersPage = lazy(() => import('@/pages/AdminUsersPage'))
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'))
// The authenticated shell (sidebar, dropdown menu, …) is only needed after login,
// so it is split out of the entry chunk that guests (login / public form) download.
const AppLayout = lazy(() =>
  import('@/components/layout/AppLayout').then((mod) => ({ default: mod.AppLayout })),
)

/** Authenticated shell: sidebar/topbar wired to the current user. */
function AppShell() {
  const { user, logout } = useAuth()
  return (
    <Suspense fallback={<RouteFallback />}>
      <AppLayout user={user} isAdmin={user?.is_admin ?? false} onLogout={() => void logout()} />
    </Suspense>
  )
}

function RouteFallback() {
  return (
    <div className="mx-auto w-full max-w-7xl p-6">
      <LoadingSkeleton variant="page" />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        {/* ---------------- Guest-only routes (logged-in users → /dashboard) ---------------- */}
        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>

        {/* ---------------- Public route (no layout, no auth) ---------------- */}
        <Route path="/f/:slug" element={<PublicFeedbackPage />} />

        {/* ---------------- Protected routes (auth required) ---------------- */}
        <Route element={<ProtectedRoute />}>
          <Route element={<AppShell />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />

            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/new" element={<NewProjectPage />} />
            <Route path="/projects/:id/settings" element={<ProjectSettingsPage />} />
            <Route path="/projects/:id/feedback" element={<FeedbackInboxPage />} />
            <Route path="/projects/:id/analytics" element={<ProjectAnalyticsPage />} />

            <Route path="/feedback/:id" element={<FeedbackDetailPage />} />

            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/settings" element={<SettingsPage />} />

            {/* ---------------- Admin routes (is_admin required) ---------------- */}
            <Route element={<AdminRoute />}>
              <Route path="/admin" element={<AdminDashboardPage />} />
              <Route path="/admin/users" element={<AdminUsersPage />} />
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  )
}
