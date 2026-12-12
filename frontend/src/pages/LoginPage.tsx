import { Link, useLocation, useNavigate } from 'react-router-dom'

import { LoginForm } from '@/components/auth/LoginForm'
import { getRedirectTarget } from '@/components/auth/ProtectedRoute'
import { AuthLayout } from '@/components/layout/AuthLayout'

export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const target = getRedirectTarget(location.state)

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Log in to your FeedbackHub account"
      footer={
        <>
          Don&apos;t have an account?{' '}
          <Link to="/register" state={location.state} className="font-medium text-violet-600 hover:underline">
            Sign up
          </Link>
        </>
      }
    >
      <LoginForm onSuccess={() => navigate(target, { replace: true })} />
    </AuthLayout>
  )
}
