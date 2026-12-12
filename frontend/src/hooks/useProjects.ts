import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { projectService } from '@/services/projectService'
import type { Project, ProjectCreate, ProjectScope, ProjectUpdate } from '@/types'

/**
 * Query key factory for projects. Every key starts with 'projects', so invalidating
 * `projectKeys.all` refreshes lists (any scope) and details alike. Lists live under
 * the string segment 'list' and details under a numeric id, so they never collide.
 */
export const projectKeys = {
  all: ['projects'] as const,
  lists: ['projects', 'list'] as const,
  list: (scope: ProjectScope) => ['projects', 'list', scope] as const,
  detail: (id: number) => ['projects', id] as const,
}

/** List projects: the current user's (`'mine'`) or every user's (`'all'`, admins only). */
export function useProjects(scope: ProjectScope = 'mine') {
  return useQuery<Project[]>({
    queryKey: projectKeys.list(scope),
    queryFn: () => projectService.list(scope),
  })
}

/** Fetch a single project. Disabled when `id` is not a positive finite number. */
export function useProject(id: number | undefined) {
  const enabled = typeof id === 'number' && Number.isFinite(id) && id > 0
  return useQuery<Project>({
    queryKey: projectKeys.detail(id ?? 0),
    queryFn: () => projectService.get(id as number),
    enabled,
  })
}

/** Create a project and refresh the project list. */
export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation<Project, unknown, ProjectCreate>({
    mutationFn: projectService.create,
    onSuccess: (project) => {
      queryClient.setQueryData(projectKeys.detail(project.id), project)
      void queryClient.invalidateQueries({ queryKey: projectKeys.all })
    },
  })
}

/** Update a project by id. */
export function useUpdateProject(id: number) {
  const queryClient = useQueryClient()
  return useMutation<Project, unknown, ProjectUpdate>({
    mutationFn: (data) => projectService.update(id, data),
    onSuccess: (project) => {
      queryClient.setQueryData(projectKeys.detail(id), project)
      void queryClient.invalidateQueries({ queryKey: projectKeys.all })
    },
  })
}

/** Delete a project by id (passed to `mutate`). */
export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation<void, unknown, number>({
    mutationFn: projectService.remove,
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: projectKeys.detail(id) })
      void queryClient.invalidateQueries({ queryKey: projectKeys.all })
      // Deleting a project cascades to its feedback and changes the dashboard overview.
      void queryClient.invalidateQueries({ queryKey: ['analytics'] })
      void queryClient.invalidateQueries({ queryKey: ['feedback'] })
    },
  })
}
