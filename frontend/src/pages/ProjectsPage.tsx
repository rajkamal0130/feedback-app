import { FolderPlus, Plus } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { GradientButton } from '@/components/common/GradientButton'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { ProjectCard } from '@/components/projects/ProjectCard'
import { ProjectScopeToggle } from '@/components/projects/ProjectScopeToggle'
import { Button } from '@/components/ui/button'
import { useProjectScope } from '@/hooks/useProjectScope'
import { useProjects } from '@/hooks/useProjects'
import { getErrorMessage } from '@/services/api'

export default function ProjectsPage() {
  const navigate = useNavigate()
  const { scope } = useProjectScope()
  const isAll = scope === 'all'
  const { data: projects, isLoading, isError, error, refetch } = useProjects(scope)

  const newProjectButton = (
    <GradientButton onClick={() => navigate('/projects/new')}>
      <Plus className="size-4" aria-hidden="true" />
      New project
    </GradientButton>
  )

  let content
  if (isLoading) {
    content = <LoadingSkeleton variant="cards" count={6} />
  } else if (isError) {
    content = (
      <EmptyState
        title="Could not load projects"
        description={getErrorMessage(error)}
        action={
          <Button variant="outline" onClick={() => void refetch()}>
            Try again
          </Button>
        }
      />
    )
  } else if (!projects || projects.length === 0) {
    content = isAll ? (
      <EmptyState
        icon={<FolderPlus aria-hidden="true" />}
        title="No projects on the platform yet"
        description="Once users create projects they will appear here."
      />
    ) : (
      <EmptyState
        icon={<FolderPlus aria-hidden="true" />}
        title="No projects yet"
        description="Create a project to get a shareable public feedback form and start collecting feedback."
        action={
          <GradientButton onClick={() => navigate('/projects/new')}>
            <Plus className="size-4" aria-hidden="true" />
            Create your first project
          </GradientButton>
        }
      />
    )
  } else {
    content = (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {projects.map((project) => (
          <ProjectCard key={project.id} project={project} showOwner={isAll} />
        ))}
      </div>
    )
  }

  const showNewButton = isAll || (projects !== undefined && projects.length > 0)

  return (
    <PageWrapper
      title="Projects"
      description={
        isAll
          ? 'Every project on the platform. Projects owned by others are read-only.'
          : 'Manage your projects and their public feedback forms.'
      }
      actions={
        <>
          <ProjectScopeToggle />
          {showNewButton ? newProjectButton : null}
        </>
      }
    >
      {content}
    </PageWrapper>
  )
}
