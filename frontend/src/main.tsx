import { QueryClientProvider } from '@tanstack/react-query'
import { LazyMotion } from 'framer-motion'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import App from '@/App'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import { Toaster } from '@/components/ui/sonner'
import { AuthProvider } from '@/context/AuthContext'
import { queryClient } from '@/lib/queryClient'
import '@/index.css'

/** framer-motion features are fetched on demand; components use the lightweight `m.*`. */
const loadMotionFeatures = () => import('@/lib/motionFeatures').then((mod) => mod.default)

// After a deploy, an open tab may request a chunk hash that no longer exists.
// Reload once to pick up the new index.html instead of showing a broken page.
window.addEventListener('vite:preloadError', () => {
  window.location.reload()
})

const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element #root not found')
}

createRoot(rootElement).render(
  <StrictMode>
    <ErrorBoundary>
      <LazyMotion features={loadMotionFeatures} strict>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AuthProvider>
              <App />
            </AuthProvider>
            <Toaster richColors closeButton position="top-right" />
          </BrowserRouter>
        </QueryClientProvider>
      </LazyMotion>
    </ErrorBoundary>
  </StrictMode>,
)
