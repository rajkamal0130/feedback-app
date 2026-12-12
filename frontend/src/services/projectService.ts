import api from '@/services/api'
import type { Project, ProjectCreate, ProjectScope, ProjectUpdate, PublicProject } from '@/types'

export const projectService = {
  /** List projects. `scope: 'all'` (admins only) returns every user's projects. */
  list: async (scope: ProjectScope = 'mine'): Promise<Project[]> =>
    (await api.get<Project[]>('/projects', { params: { scope } })).data,
  get: async (id: number): Promise<Project> => (await api.get<Project>(`/projects/${id}`)).data,
  create: async (data: ProjectCreate): Promise<Project> =>
    (await api.post<Project>('/projects', data)).data,
  update: async (id: number, data: ProjectUpdate): Promise<Project> =>
    (await api.put<Project>(`/projects/${id}`, data)).data,
  remove: async (id: number): Promise<void> => {
    await api.delete(`/projects/${id}`)
  },
  getPublic: async (slug: string): Promise<PublicProject> =>
    (await api.get<PublicProject>(`/public/${slug}`)).data,
}
