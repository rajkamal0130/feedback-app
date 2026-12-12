import { renderHook, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it } from 'vitest'

import { ProjectScopeToggle } from '@/components/projects/ProjectScopeToggle'
import { AuthContext } from '@/context/AuthContext'
import { getProjectAccess, useProjectAccess } from '@/hooks/useProjectAccess'
import { useProjectScope } from '@/hooks/useProjectScope'

import { makeAuth, testUser } from '../auth/testUtils'
import { project, renderRoute } from '../pages/pageUtils'

const admin = { ...testUser, is_admin: true }
const othersProject = { ...project, id: 8, user_id: 2, owner_name: 'Grace Hopper', owner_email: 'grace@example.com' }

function ScopeProbe() {
  const { scope } = useProjectScope()
  return <span data-testid="scope">{scope}</span>
}

function renderToggle(route: string, user = admin) {
  return renderRoute(
    <>
      <ProjectScopeToggle />
      <ScopeProbe />
    </>,
    { route, path: '/projects', auth: makeAuth({ user }) },
  )
}

describe('ScopeToggle / useProjectScope', () => {
  it("defaults to 'all' for admins when the URL has no scope", () => {
    renderToggle('/projects')
    expect(screen.getByTestId('scope')).toHaveTextContent('all')
    expect(screen.getByRole('tab', { name: 'All projects' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'My projects' })).toHaveAttribute('aria-selected', 'false')
  })

  it('reads the scope from the URL and writes it back when switched', async () => {
    const user = userEvent.setup()
    renderToggle('/projects?scope=mine')
    expect(screen.getByTestId('scope')).toHaveTextContent('mine')
    await user.click(screen.getByRole('tab', { name: 'All projects' }))
    expect(screen.getByTestId('location')).toHaveTextContent('/projects?scope=all')
    expect(screen.getByTestId('scope')).toHaveTextContent('all')
  })

  it("is hidden for non-admins, who are always 'mine' (even with ?scope=all)", () => {
    renderToggle('/projects?scope=all', testUser)
    expect(screen.queryByRole('tablist', { name: 'Project scope' })).not.toBeInTheDocument()
    expect(screen.getByTestId('scope')).toHaveTextContent('mine')
  })
})

describe('useProjectAccess', () => {
  it('is neither owner nor read-only while the project or user is unknown', () => {
    expect(getProjectAccess(undefined, admin)).toEqual({ isOwner: false, isReadOnly: false, ownerName: null })
    expect(getProjectAccess(project, null)).toEqual({ isOwner: false, isReadOnly: false, ownerName: 'Ada Lovelace' })
  })

  it('marks the owner as owner, not read-only', () => {
    expect(getProjectAccess(project, testUser)).toEqual({
      isOwner: true,
      isReadOnly: false,
      ownerName: 'Ada Lovelace',
    })
  })

  it("marks another user's project as read-only", () => {
    expect(getProjectAccess(othersProject, admin)).toEqual({
      isOwner: false,
      isReadOnly: true,
      ownerName: 'Grace Hopper',
    })
  })

  it('reads the user from the auth context', () => {
    const wrapper = ({ children }: { children: ReactNode }) => (
      <AuthContext.Provider value={makeAuth({ user: admin })}>{children}</AuthContext.Provider>
    )
    const { result } = renderHook(() => useProjectAccess(othersProject), { wrapper })
    expect(result.current.isReadOnly).toBe(true)
    expect(result.current.isOwner).toBe(false)
  })
})
