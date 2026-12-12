import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { EmptyState } from '@/components/common/EmptyState'
import { GlassCard } from '@/components/common/GlassCard'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { DeleteProjectDialog } from '@/components/projects/DeleteProjectDialog'
import { ProjectForm } from '@/components/projects/ProjectForm'
import { PublicLinkCopy } from '@/components/projects/PublicLinkCopy'
import { ReadOnlyBanner } from '@/components/projects/ReadOnlyBanner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { useProjectAccess } from '@/hooks/useProjectAccess'
import { useDeleteProject, useProject, useUpdateProject } from '@/hooks/useProjects'
import { getErrorMessage } from '@/services/api'
import type { Project, ProjectCreate } from '@/types'

function SectionHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="space-y-1">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{description}</p>
    </div>
  )
}

/** Disabled view of the project's fields for admins viewing another user's project. */
function ReadOnlyProjectDetails({ project }: { project: Project }) {
  return (
    <div className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="project-name">Name</Label>
        <Input id="project-name" value={project.name} disabled readOnly />
      </div>
      <div className="space-y-2">
        <Label htmlFor="project-description">Description</Label>
        <Textarea id="project-description" rows={3} value={project.description ?? ''} disabled readOnly />
      </div>
      <div className="space-y-2">
        <Label htmlFor="project-slug">Public URL slug</Label>
        <Input id="project-slug" value={project.slug} disabled readOnly className="font-mono" />
      </div>
      <p className="text-sm text-muted-foreground">
        Public form is {project.is_active ? 'live' : 'turned off'}.
      </p>
    </div>
  )
}

function ReadOnlyProjectSettings({ project }: { project: Project }) {
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <GlassCard hoverable={false} className="space-y-4 lg:col-span-2">
        <SectionHeader title="General" description="Name, description and public URL of this project." />
        <ReadOnlyProjectDetails project={project} />
      </GlassCard>
      <div className="space-y-6">
        <GlassCard hoverable={false} className="space-y-4">
          <SectionHeader title="Public form" description="Share this link to collect feedback." />
          <PublicLinkCopy slug={project.slug} isActive={project.is_active} />
        </GlassCard>
      </div>
    </div>
  )
}

function ProjectSettingsContent({ project }: { project: Project }) {
  const navigate = useNavigate()
  const updateProject = useUpdateProject(project.id)
  const deleteProject = useDeleteProject()
  const [togglingActive, setTogglingActive] = useState(false)

  const handleSave = async (data: ProjectCreate) => {
    await updateProject.mutateAsync(data)
    toast.success('Project updated')
  }

  const handleToggleActive = async (checked: boolean) => {
    setTogglingActive(true)
    try {
      await updateProject.mutateAsync({ is_active: checked })
      toast.success(checked ? 'Public form enabled' : 'Public form disabled')
    } catch (err: unknown) {
      toast.error(getErrorMessage(err))
    } finally {
      setTogglingActive(false)
    }
  }

  const handleDelete = async () => {
    try {
      await deleteProject.mutateAsync(project.id)
    } catch (err: unknown) {
      toast.error(getErrorMessage(err))
      throw err
    }
    toast.success(`Project "${project.name}" deleted`)
    navigate('/projects', { replace: true })
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <GlassCard hoverable={false} className="space-y-4 lg:col-span-2">
        <SectionHeader title="General" description="Name, description and public URL of this project." />
        <ProjectForm project={project} onSubmit={handleSave} />
      </GlassCard>

      <div className="space-y-6">
        <GlassCard hoverable={false} className="space-y-4">
          <SectionHeader title="Public form" description="Share this link to collect feedback." />
          <PublicLinkCopy slug={project.slug} isActive={project.is_active} />
          <div className="flex items-center justify-between gap-4 rounded-lg border px-3 py-3">
            <div className="space-y-0.5">
              <Label htmlFor="project-active">Accept feedback</Label>
              <p className="text-xs text-muted-foreground">
                {project.is_active ? 'The public form is live.' : 'The public form is turned off.'}
              </p>
            </div>
            <Switch
              id="project-active"
              checked={project.is_active}
              disabled={togglingActive}
              onCheckedChange={(checked) => void handleToggleActive(checked)}
            />
          </div>
        </GlassCard>

        <GlassCard hoverable={false} className="space-y-4 border-destructive/30">
          <SectionHeader
            title="Danger zone"
            description="Deleting a project removes all of its feedback permanently."
          />
          <DeleteProjectDialog project={project} onConfirm={handleDelete} isDeleting={deleteProject.isPending} />
        </GlassCard>
      </div>
    </div>
  )
}

export default function ProjectSettingsPage() {
  const params = useParams<{ id: string }>()
  const projectId = Number(params.id)
  const isValidId = Number.isInteger(projectId) && projectId > 0
  const { data: project, isLoading, isError, error } = useProject(isValidId ? projectId : undefined)
  const { isReadOnly } = useProjectAccess(project)

  let content
  if (!isValidId || isError) {
    content = (
      <EmptyState
        title="Project not found"
        description={isError ? getErrorMessage(error) : 'This project does not exist.'}
        action={
          <Button variant="outline" asChild>
            <Link to="/projects">Back to projects</Link>
          </Button>
        }
      />
    )
  } else if (isLoading || !project) {
    content = <LoadingSkeleton variant="cards" count={3} />
  } else {
    content = isReadOnly ? (
      <>
        <ReadOnlyBanner project={project} />
        <ReadOnlyProjectSettings project={project} />
      </>
    ) : (
      <ProjectSettingsContent project={project} />
    )
  }

  return (
    <PageWrapper
      title={project ? `${project.name} settings` : 'Project settings'}
      description={
        isReadOnly ? 'View the project and its public feedback form.' : 'Configure the project and its public feedback form.'
      }
      actions={
        <Button variant="ghost" asChild>
          <Link to="/projects">
            <ArrowLeft aria-hidden="true" /> All projects
          </Link>
        </Button>
      }
    >
      {content}
    </PageWrapper>
  )
}
