import { useNavigate } from 'react-router-dom'

import { GradientButton } from '@/components/common/GradientButton'
import { MeshBackground } from '@/components/common/MeshBackground'
import { PageWrapper } from '@/components/common/PageWrapper'

export default function NotFoundPage() {
  const navigate = useNavigate()
  return (
    <div className="relative flex min-h-screen items-center justify-center px-4">
      <MeshBackground />
      <PageWrapper className="items-center text-center">
        <p className="bg-gradient-to-r from-violet-600 to-pink-500 bg-clip-text text-7xl font-extrabold text-transparent">
          404
        </p>
        <div className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight">Page not found</h1>
          <p className="text-sm text-muted-foreground">The page you are looking for does not exist or was moved.</p>
        </div>
        <GradientButton onClick={() => navigate('/dashboard')}>Back to dashboard</GradientButton>
      </PageWrapper>
    </div>
  )
}
