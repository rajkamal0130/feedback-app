import { format } from 'date-fns'
import { BarChart3, Copy, Download, ExternalLink, Plus, SearchX } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'

import { EmptyState } from '@/components/common/EmptyState'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { AddFeedbackDialog } from '@/components/feedback/AddFeedbackDialog'
import { FeedbackFilters } from '@/components/feedback/FeedbackFilters'
import { FeedbackTable } from '@/components/feedback/FeedbackTable'
import { Pagination } from '@/components/feedback/Pagination'
import { ReadOnlyBanner } from '@/components/projects/ReadOnlyBanner'
import {
  DEFAULT_PAGE_SIZE,
  filtersFromSearchParams,
  filtersToSearchParams,
  hasActiveFilters,
  withoutPagination,
} from '@/components/feedback/filterUtils'
import { Button } from '@/components/ui/button'
import { useFeedbackList, useTags } from '@/hooks/useFeedback'
import { useProjectAccess } from '@/hooks/useProjectAccess'
import { useProject } from '@/hooks/useProjects'
import { analyticsService } from '@/services/analyticsService'
import { downloadBlob } from '@/lib/download'
import { getErrorMessage, getErrorMessageAsync } from '@/services/api'
import type { FeedbackFilters as FeedbackFiltersValue } from '@/types'

export default function FeedbackInboxPage() {
  const params = useParams<{ id: string }>()
  const projectId = Number(params.id)
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = filtersFromSearchParams(searchParams)

  const [addOpen, setAddOpen] = useState(false)
  const [exporting, setExporting] = useState(false)

  const projectQuery = useProject(projectId)
  const feedbackQuery = useFeedbackList(projectId, filters)
  const { data: tags = [] } = useTags(projectId)

  const project = projectQuery.data
  const { isReadOnly } = useProjectAccess(project)
  const publicUrl = project ? `${window.location.origin}/f/${project.slug}` : ''

  const setFilters = (next: FeedbackFiltersValue) => {
    setSearchParams(filtersToSearchParams(next), { replace: true })
  }

  const handleExport = async () => {
    setExporting(true)
    try {
      const blob = await analyticsService.exportCsv(projectId, withoutPagination(filters))
      const slug = project?.slug ?? `project-${projectId}`
      downloadBlob(blob, `${slug}-feedback-${format(new Date(), 'yyyy-MM-dd')}.csv`)
      toast.success('CSV export downloaded')
    } catch (err: unknown) {
      toast.error(await getErrorMessageAsync(err))
    } finally {
      setExporting(false)
    }
  }

  const copyPublicUrl = async () => {
    try {
      await navigator.clipboard.writeText(publicUrl)
      toast.success('Public link copied')
    } catch {
      toast.error('Could not copy the link')
    }
  }

  if (!Number.isFinite(projectId) || projectId <= 0 || projectQuery.isError) {
    return (
      <PageWrapper title="Feedback inbox">
        <EmptyState
          title="Project not found"
          description={
            projectQuery.isError
              ? getErrorMessage(projectQuery.error)
              : 'This project does not exist or you do not have access to it.'
          }
          action={
            <Button asChild variant="outline">
              <Link to="/projects">Back to projects</Link>
            </Button>
          }
        />
      </PageWrapper>
    )
  }

  const data = feedbackQuery.data
  const filtering = hasActiveFilters(filters)
  const isEmptyProject = data !== undefined && data.total === 0 && !filtering

  return (
    <PageWrapper
      title={project ? project.name : 'Feedback inbox'}
      description={
        data ? `${data.total} feedback item${data.total === 1 ? '' : 's'}${filtering ? ' matching filters' : ''}` : 'Feedback inbox'
      }
      actions={
        <>
          {project && (
            <Button asChild variant="ghost" size="sm">
              <a href={`/f/${project.slug}`} target="_blank" rel="noopener noreferrer">
                <ExternalLink aria-hidden="true" />
                Public form
              </a>
            </Button>
          )}
          <Button asChild variant="outline" size="sm">
            <Link to={`/projects/${projectId}/analytics`}>
              <BarChart3 aria-hidden="true" />
              Analytics
            </Link>
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleExport()}
            disabled={exporting || isEmptyProject}
          >
            <Download aria-hidden="true" />
            {exporting ? 'Exporting…' : 'Export CSV'}
          </Button>
          {!isReadOnly && (
            <Button size="sm" onClick={() => setAddOpen(true)}>
              <Plus aria-hidden="true" />
              Add feedback
            </Button>
          )}
        </>
      }
    >
      {project && isReadOnly && <ReadOnlyBanner project={project} />}

      {!isEmptyProject && <FeedbackFilters value={filters} onChange={setFilters} tags={tags} />}

      {feedbackQuery.isPending && <LoadingSkeleton variant="table" />}

      {feedbackQuery.isError && !data && (
        <EmptyState
          title="Could not load feedback"
          description={getErrorMessage(feedbackQuery.error)}
          action={
            <Button variant="outline" onClick={() => void feedbackQuery.refetch()}>
              Try again
            </Button>
          }
        />
      )}

      {isEmptyProject && (
        <EmptyState
          title="No feedback yet"
          description={
            isReadOnly
              ? 'This project has not received any feedback yet.'
              : 'Share your public feedback form to start collecting feedback, or add feedback manually.'
          }
          action={
            project ? (
              <div className="flex flex-col items-center gap-3">
                <div className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2">
                  <code className="text-sm break-all">{publicUrl}</code>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => void copyPublicUrl()}
                    aria-label="Copy public link"
                  >
                    <Copy aria-hidden="true" />
                  </Button>
                </div>
                {!isReadOnly && (
                  <Button size="sm" onClick={() => setAddOpen(true)}>
                    <Plus aria-hidden="true" />
                    Add feedback
                  </Button>
                )}
              </div>
            ) : undefined
          }
        />
      )}

      {data && data.total === 0 && filtering && (
        <EmptyState
          icon={<SearchX aria-hidden="true" />}
          title="No matching feedback"
          description="Try adjusting or clearing your filters."
          action={
            <Button variant="outline" onClick={() => setFilters({ page: 1, page_size: DEFAULT_PAGE_SIZE })}>
              Clear filters
            </Button>
          }
        />
      )}

      {data && data.items.length > 0 && (
        <>
          <FeedbackTable items={data.items} isFetching={feedbackQuery.isPlaceholderData} />
          <Pagination
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onPageChange={(page) => setFilters({ ...filters, page })}
          />
        </>
      )}

      {/* Page beyond the last one (e.g. after deletes / stale link). */}
      {data && data.items.length === 0 && data.total > 0 && (
        <EmptyState
          title="Nothing on this page"
          action={
            <Button variant="outline" onClick={() => setFilters({ ...filters, page: 1 })}>
              Go to first page
            </Button>
          }
        />
      )}

      {!isReadOnly && <AddFeedbackDialog projectId={projectId} open={addOpen} onOpenChange={setAddOpen} />}
    </PageWrapper>
  )
}
