import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { analyticsService } from '@/services/analyticsService'
import type {
  AnalyticsSummary,
  BreakdownBy,
  ChartPoint,
  DashboardOverview,
  DateRangeParams,
  ProjectScope,
  TrendInterval,
  TrendPoint,
} from '@/types'

/** Query key factory for analytics. All keys start with 'analytics'. */
export const analyticsKeys = {
  all: ['analytics'] as const,
  project: (projectId: number) => ['analytics', 'project', projectId] as const,
  summary: (projectId: number, range: DateRangeParams) =>
    ['analytics', 'project', projectId, 'summary', range.from ?? null, range.to ?? null] as const,
  trend: (projectId: number, interval: TrendInterval, range: DateRangeParams) =>
    ['analytics', 'project', projectId, 'trend', interval, range.from ?? null, range.to ?? null] as const,
  breakdown: (projectId: number, by: BreakdownBy, range: DateRangeParams) =>
    ['analytics', 'project', projectId, 'breakdown', by, range.from ?? null, range.to ?? null] as const,
  topTags: (projectId: number, range: DateRangeParams) =>
    ['analytics', 'project', projectId, 'top-tags', range.from ?? null, range.to ?? null] as const,
  overviewAll: ['analytics', 'overview'] as const,
  overview: (scope: ProjectScope) => ['analytics', 'overview', scope] as const,
}

function isValidId(id: number | undefined): id is number {
  return typeof id === 'number' && Number.isFinite(id) && id > 0
}

/** KPI summary for a project over a date range. */
export function useAnalyticsSummary(projectId: number | undefined, range: DateRangeParams) {
  return useQuery<AnalyticsSummary>({
    queryKey: analyticsKeys.summary(projectId ?? 0, range),
    queryFn: () => analyticsService.summary(projectId as number, range),
    enabled: isValidId(projectId),
    placeholderData: keepPreviousData,
  })
}

/** Zero-filled feedback volume over time. */
export function useTrend(projectId: number | undefined, interval: TrendInterval, range: DateRangeParams) {
  return useQuery<TrendPoint[]>({
    queryKey: analyticsKeys.trend(projectId ?? 0, interval, range),
    queryFn: () => analyticsService.trend(projectId as number, interval, range),
    enabled: isValidId(projectId),
    placeholderData: keepPreviousData,
  })
}

/** Counts grouped by category, status or rating. */
export function useBreakdown(projectId: number | undefined, by: BreakdownBy, range: DateRangeParams) {
  return useQuery<ChartPoint[]>({
    queryKey: analyticsKeys.breakdown(projectId ?? 0, by, range),
    queryFn: () => analyticsService.breakdown(projectId as number, by, range),
    enabled: isValidId(projectId),
    placeholderData: keepPreviousData,
  })
}

/** Top 10 tags by usage. */
export function useTopTags(projectId: number | undefined, range: DateRangeParams) {
  return useQuery<ChartPoint[]>({
    queryKey: analyticsKeys.topTags(projectId ?? 0, range),
    queryFn: () => analyticsService.topTags(projectId as number, range),
    enabled: isValidId(projectId),
    placeholderData: keepPreviousData,
  })
}

/** Cross-project dashboard overview: the user's own projects, or every project (`'all'`, admins only). */
export function useDashboardOverview(scope: ProjectScope = 'mine') {
  return useQuery<DashboardOverview>({
    queryKey: analyticsKeys.overview(scope),
    queryFn: () => analyticsService.overview(scope),
  })
}
