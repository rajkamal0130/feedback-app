import { toast } from 'sonner'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { getRedirectTarget } from '@/components/auth/ProtectedRoute'
import { RegisterForm } from '@/components/auth/RegisterForm'
import { AuthLayout } from '@/components/layout/AuthLayout'

export default function RegisterPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const target = getRedirectTarget(location.state)

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Start collecting feedback in minutes"
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" state={location.state} className="font-medium text-violet-600 hover:underline">
            Log in
          </Link>
        </>
      }
    >
      <RegisterForm
        onSuccess={(user) => {
          toast.success(`Welcome to FeedbackHub, ${user.full_name}!`)
          navigate(target, { replace: true })
        }}
      />
    </AuthLayout>
  )
}
