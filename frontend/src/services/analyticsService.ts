import api from '@/services/api'
import type {
  AnalyticsSummary,
  BreakdownBy,
  ChartPoint,
  DashboardOverview,
  DateRangeParams,
  FeedbackFilters,
  ProjectScope,
  TrendInterval,
  TrendPoint,
} from '@/types'

export const analyticsService = {
  summary: async (projectId: number, range: DateRangeParams = {}): Promise<AnalyticsSummary> =>
    (await api.get<AnalyticsSummary>(`/projects/${projectId}/analytics/summary`, { params: range }))
      .data,
  trend: async (
    projectId: number,
    interval: TrendInterval,
    range: DateRangeParams = {},
  ): Promise<TrendPoint[]> =>
    (
      await api.get<TrendPoint[]>(`/projects/${projectId}/analytics/trend`, {
        params: { interval, ...range },
      })
    ).data,
  breakdown: async (
    projectId: number,
    by: BreakdownBy,
    range: DateRangeParams = {},
  ): Promise<ChartPoint[]> =>
    (
      await api.get<ChartPoint[]>(`/projects/${projectId}/analytics/breakdown`, {
        params: { by, ...range },
      })
    ).data,
  topTags: async (projectId: number, range: DateRangeParams = {}): Promise<ChartPoint[]> =>
    (await api.get<ChartPoint[]>(`/projects/${projectId}/analytics/top-tags`, { params: range }))
      .data,
  exportCsv: async (projectId: number, filters: FeedbackFilters = {}): Promise<Blob> =>
    (
      await api.get<Blob>(`/projects/${projectId}/feedback/export`, {
        params: filters,
        responseType: 'blob',
      })
    ).data,
  /** Dashboard overview. `scope: 'all'` (admins only) aggregates across every project. */
  overview: async (scope: ProjectScope = 'mine'): Promise<DashboardOverview> =>
    (await api.get<DashboardOverview>('/dashboard/overview', { params: { scope } })).data,
}
