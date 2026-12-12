import { useAuth } from '@/hooks/useAuth'
import type { Project, User } from '@/types'

export interface ProjectAccess {
  /** The current user owns the project. */
  isOwner: boolean
  /** The current user can view but not change the project (an admin viewing someone else's). */
  isReadOnly: boolean
  /** Owner's display name, or null while the project is unknown. */
  ownerName: string | null
}

/** Pure access calculation, shared by the hook and tests. */
export function getProjectAccess(project: Project | undefined, user: User | null): ProjectAccess {
  const isOwner = !!project && !!user && project.user_id === user.id
  const isReadOnly = !!project && !!user && project.user_id !== user.id
  return { isOwner, isReadOnly, ownerName: project?.owner_name ?? null }
}

/**
 * Whether the current user owns `project` or only has read access to it.
 *
 * The backend only returns another user's project to admins, so "loaded but not mine"
 * means admin read-only access. While the project is loading both flags are false.
 */
export function useProjectAccess(project?: Project): ProjectAccess {
  const { user } = useAuth()
  return getProjectAccess(project, user)
}
