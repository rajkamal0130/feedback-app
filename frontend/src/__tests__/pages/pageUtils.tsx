import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, type RenderResult } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'

import { AuthContext, type AuthContextValue } from '@/context/AuthContext'
import type { Feedback, Project, Tag } from '@/types'

import { makeAuth, testUser } from '../auth/testUtils'
import { LocationProbe } from './LocationProbe'

export const project: Project = {
  id: 7,
  user_id: 1,
  owner_name: 'Ada Lovelace',
  owner_email: 'ada@example.com',
  name: 'Acme App',
  slug: 'acme-app',
  description: 'Our product',
  is_active: true,
  feedback_count: 2,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

export const tag: Tag = {
  id: 3,
  project_id: 7,
  name: 'ui',
  color: '#6366f1',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

export function makeFeedback(overrides: Partial<Feedback> = {}): Feedback {
  return {
    id: 5,
    project_id: 7,
    title: 'Login button broken',
    message: 'Clicking login does nothing',
    category: 'bug',
    rating: 2,
    status: 'new',
    submitter_name: null,
    submitter_email: null,
    source: 'form',
    tags: [],
    created_at: '2026-03-01T10:00:00Z',
    updated_at: '2026-03-01T10:00:00Z',
    ...overrides,
  }
}

/**
 * Render `element` at `route`, matched by `path`, inside fresh QueryClient + auth context.
 * Every other path renders only the LocationProbe (so redirects/navigation are observable).
 */
export function renderRoute(
  element: ReactElement,
  {
    route,
    path,
    auth = makeAuth({ user: testUser }),
  }: { route: string; path: string; auth?: AuthContextValue },
): RenderResult & { queryClient: QueryClient } {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={auth}>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route path={path} element={element} />
            <Route path="*" element={null} />
          </Routes>
          <LocationProbe />
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
  return { ...result, queryClient }
}

/** Radix primitives use pointer-capture / scrollIntoView APIs jsdom doesn't implement. */
export function stubPointerApis(): void {
  const proto = window.HTMLElement.prototype as unknown as Record<string, unknown>
  proto.hasPointerCapture ??= () => false
  proto.setPointerCapture ??= () => undefined
  proto.releasePointerCapture ??= () => undefined
  proto.scrollIntoView ??= () => undefined
}
