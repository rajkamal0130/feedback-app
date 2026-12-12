import { CheckCircle2, Download, Inbox, MessageSquare, Sparkles, Star } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'

import { CategoryBarChart } from '@/components/charts/CategoryBarChart'
import { formatCount } from '@/components/charts/chartUtils'
import { DateRangePicker } from '@/components/charts/DateRangePicker'
import {
  autoInterval,
  clampRange,
  DEFAULT_PRESET,
  describeRange,
  presetToRange,
  rangeLengthDays,
} from '@/components/charts/dateRange'
import { RatingBarChart } from '@/components/charts/RatingBarChart'
import { StatusDonutChart } from '@/components/charts/StatusDonutChart'
import { TopTagsList } from '@/components/charts/TopTagsList'
import { VolumeLineChart } from '@/components/charts/VolumeLineChart'
import { EmptyState } from '@/components/common/EmptyState'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { StatTile } from '@/components/common/StatTile'
import { ReadOnlyBanner } from '@/components/projects/ReadOnlyBanner'
import { Button } from '@/components/ui/button'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAnalyticsSummary, useBreakdown, useTopTags, useTrend } from '@/hooks/useAnalytics'
import { useProjectAccess } from '@/hooks/useProjectAccess'
import { useProject } from '@/hooks/useProjects'
import { analyticsService } from '@/services/analyticsService'
import { downloadBlob } from '@/lib/download'
import { getErrorMessage, getErrorMessageAsync } from '@/services/api'
import type { DateRangeParams, TrendInterval } from '@/types'

const INTERVALS: readonly { value: TrendInterval; label: string }[] = [
  { value: 'day', label: 'Day' },
  { value: 'week', label: 'Week' },
  { value: 'month', label: 'Month' },
]

function isInterval(value: string | null): value is TrendInterval {
  return value === 'day' || value === 'week' || value === 'month'
}

export default function ProjectAnalyticsPage() {
  const { id } = useParams<{ id: string }>()
  const projectId = Number(id)
  const validId = Number.isInteger(projectId) && projectId > 0
  const [searchParams, setSearchParams] = useSearchParams()
  const [exporting, setExporting] = useState(false)

  // Range lives in the URL (?from=&to=&interval=) so views are shareable.
  const range: Required<DateRangeParams> =
    clampRange({ from: searchParams.get('from') ?? undefined, to: searchParams.get('to') ?? undefined }) ??
    presetToRange(DEFAULT_PRESET)
  const intervalParam = searchParams.get('interval')
  const interval: TrendInterval = isInterval(intervalParam) ? intervalParam : autoInterval(range)
  const days = rangeLengthDays(range)

  const project = useProject(validId ? projectId : undefined)
  const summary = useAnalyticsSummary(validId ? projectId : undefined, range)
  const trend = useTrend(validId ? projectId : undefined, interval, range)
  const categories = useBreakdown(validId ? projectId : undefined, 'category', range)
  const statuses = useBreakdown(validId ? projectId : undefined, 'status', range)
  const ratings = useBreakdown(validId ? projectId : undefined, 'rating', range)
  const topTags = useTopTags(validId ? projectId : undefined, range)
  const { isReadOnly } = useProjectAccess(project.data)

  function handleRangeChange(next: Required<DateRangeParams>) {
    setSearchParams(
      (prev) => {
        const params = new URLSearchParams(prev)
        params.set('from', next.from)
        params.set('to', next.to)
        params.delete('interval') // re-pick automatically for the new span
        return params
      },
      { replace: true },
    )
  }

  function handleIntervalChange(value: string) {
    if (!isInterval(value)) return
    setSearchParams(
      (prev) => {
        const params = new URLSearchParams(prev)
        params.set('from', range.from)
        params.set('to', range.to)
        params.set('interval', value)
        return params
      },
      { replace: true },
    )
  }

  async function handleExport() {
    if (!validId) return
    setExporting(true)
    try {
      const blob = await analyticsService.exportCsv(projectId, range)
      const slug = project.data?.slug ?? `project-${projectId}`
      downloadBlob(blob, `${slug}-feedback-${range.from}-to-${range.to}.csv`)
      toast.success('CSV export downloaded')
    } catch (err: unknown) {
      toast.error(await getErrorMessageAsync(err))
    } finally {
      setExporting(false)
    }
  }

  if (!validId || project.isError) {
    return (
      <PageWrapper title="Analytics">
        <EmptyState
          title="Project not found"
          description={project.isError ? getErrorMessage(project.error) : 'This project does not exist.'}
          action={
            <Button asChild variant="outline">
              <Link to="/projects">Back to projects</Link>
            </Button>
          }
        />
      </PageWrapper>
    )
  }

  const s = summary.data
  const deltaLabel = `vs previous ${days} days`
  const rangeText = describeRange(range)

  return (
    <PageWrapper
      title={project.data ? `${project.data.name} analytics` : 'Analytics'}
      description={`Feedback trends for ${rangeText}`}
      actions={
        <>
          <Button asChild variant="outline">
            <Link to={`/projects/${projectId}/feedback`}>
              <Inbox aria-hidden="true" />
              Open inbox
            </Link>
          </Button>
          <Button onClick={() => void handleExport()} disabled={exporting}>
            <Download aria-hidden="true" />
            {exporting ? 'Exporting…' : 'Export CSV'}
          </Button>
        </>
      }
    >
      {isReadOnly && project.data && <ReadOnlyBanner project={project.data} />}

      {/* Filters: one row, above everything they scope. */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <DateRangePicker value={range} onChange={handleRangeChange} />
        <Tabs value={interval} onValueChange={handleIntervalChange}>
          <TabsList aria-label="Trend interval">
            {INTERVALS.map((i) => (
              <TabsTrigger key={i.value} value={i.value}>
                {i.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
      </div>

      {summary.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getErrorMessage(summary.error)}
        </p>
      )}

      {summary.isPending ? (
        <LoadingSkeleton variant="stats" count={4} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatTile label="Total feedback" value={formatCount(s?.total ?? 0)} icon={<MessageSquare />} />
          <StatTile
            label="New in period"
            value={formatCount(s?.new_in_period ?? 0)}
            delta={s?.new_in_period_change}
            deltaLabel={deltaLabel}
            icon={<Sparkles />}
          />
          <StatTile
            label="Avg rating"
            value={s?.avg_rating != null ? s.avg_rating.toFixed(1) : '—'}
            delta={s?.avg_rating_change}
            deltaLabel={deltaLabel}
            icon={<Star />}
          />
          <StatTile
            label="Resolved"
            value={`${Math.round(s?.resolved_pct ?? 0)}%`}
            delta={s?.resolved_pct_change}
            deltaLabel={deltaLabel}
            icon={<CheckCircle2 />}
          />
        </div>
      )}

      <VolumeLineChart
        data={trend.data}
        interval={interval}
        title="Feedback volume"
        description={`New feedback per ${interval}, ${rangeText}`}
        loading={trend.isPending}
        fetching={trend.isFetching && !trend.isPending}
        error={trend.error}
        onRetry={() => void trend.refetch()}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <CategoryBarChart
          data={categories.data}
          loading={categories.isPending}
          fetching={categories.isFetching && !categories.isPending}
          error={categories.error}
          onRetry={() => void categories.refetch()}
        />
        <StatusDonutChart
          data={statuses.data}
          loading={statuses.isPending}
          fetching={statuses.isFetching && !statuses.isPending}
          error={statuses.error}
          onRetry={() => void statuses.refetch()}
        />
        <RatingBarChart
          data={ratings.data}
          loading={ratings.isPending}
          fetching={ratings.isFetching && !ratings.isPending}
          error={ratings.error}
          onRetry={() => void ratings.refetch()}
        />
        <TopTagsList
          data={topTags.data}
          loading={topTags.isPending}
          fetching={topTags.isFetching && !topTags.isPending}
          error={topTags.error}
          onRetry={() => void topTags.refetch()}
        />
      </div>
    </PageWrapper>
  )
}
