import { zodResolver } from '@hookform/resolvers/zod'
import { Globe } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { FormError, FormField } from '@/components/auth/FormField'
import { publicFormUrl, slugify } from '@/components/projects/projectUtils'
import { GradientButton } from '@/components/common/GradientButton'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { getErrorMessage } from '@/services/api'
import type { Project, ProjectCreate } from '@/types'

const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/

const projectSchema = z.object({
  name: z.string().trim().min(1, 'Project name is required').max(100, 'Name must be at most 100 characters'),
  description: z.string().trim().max(500, 'Description must be at most 500 characters'),
  slug: z
    .string()
    .trim()
    .toLowerCase()
    .max(120, 'Slug must be at most 120 characters')
    .refine((v) => v === '' || SLUG_PATTERN.test(v), {
      message: 'Use lowercase letters, numbers and single hyphens (e.g. my-product)',
    }),
})

type ProjectFormInput = z.input<typeof projectSchema>
type ProjectFormOutput = z.output<typeof projectSchema>

export interface ProjectFormProps {
  /** Existing project when editing; omit to create. */
  project?: Project
  /** Called with the cleaned payload. Throw to show the error in the form. */
  onSubmit: (data: ProjectCreate) => Promise<void>
  submitLabel?: string
  /** Extra controls rendered next to the submit button (e.g. Cancel). */
  secondaryAction?: ReactNode
}

export function ProjectForm({ project, onSubmit, submitLabel, secondaryAction }: ProjectFormProps) {
  const isEdit = project !== undefined
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    control,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProjectFormInput, unknown, ProjectFormOutput>({
    resolver: zodResolver(projectSchema),
    defaultValues: {
      name: project?.name ?? '',
      description: project?.description ?? '',
      slug: project?.slug ?? '',
    },
  })

  const name = useWatch({ control, name: 'name' }) ?? ''
  const slugInput = useWatch({ control, name: 'slug' }) ?? ''
  const typedSlug = slugInput.trim().toLowerCase()
  const previewSlug = typedSlug !== '' ? typedSlug : isEdit ? project.slug : slugify(name)
  const isAutoSlug = typedSlug === '' && !isEdit

  const submit = handleSubmit(async (values) => {
    setServerError(null)
    const payload: ProjectCreate = {
      name: values.name,
      description: values.description === '' ? null : values.description,
    }
    if (values.slug !== '') payload.slug = values.slug
    try {
      await onSubmit(payload)
      if (isEdit) reset(values)
    } catch (err: unknown) {
      setServerError(getErrorMessage(err))
    }
  })

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <FormError message={serverError} />
      <FormField id="project-name" label="Name" error={errors.name?.message}>
        <Input
          id="project-name"
          placeholder="My awesome product"
          aria-invalid={errors.name ? true : undefined}
          {...register('name')}
        />
      </FormField>
      <FormField
        id="project-description"
        label="Description"
        error={errors.description?.message}
        hint="Optional. Shown at the top of your public feedback form."
      >
        <Textarea
          id="project-description"
          rows={3}
          placeholder="What is this project about?"
          aria-invalid={errors.description ? true : undefined}
          {...register('description')}
        />
      </FormField>
      <FormField
        id="project-slug"
        label="Public URL slug"
        error={errors.slug?.message}
        hint={isEdit ? 'Changing the slug breaks previously shared links.' : 'Optional. Generated from the name if left blank.'}
      >
        <Input
          id="project-slug"
          placeholder={isEdit ? project.slug : slugify(name) || 'my-product'}
          aria-invalid={errors.slug ? true : undefined}
          autoCapitalize="none"
          spellCheck={false}
          {...register('slug')}
        />
      </FormField>
      <div className="flex items-start gap-2 rounded-lg border bg-muted/40 px-3 py-2 text-sm">
        <Globe className="mt-0.5 size-4 shrink-0 text-violet-600" aria-hidden="true" />
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">Public feedback form{isAutoSlug ? ' (approximate, final slug is assigned on save)' : ''}</p>
          <p className="truncate font-mono text-xs" data-testid="public-url-preview">
            {previewSlug ? publicFormUrl(previewSlug) : `${window.location.origin}/f/...`}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-end gap-2">
        {secondaryAction}
        <GradientButton type="submit" loading={isSubmitting} disabled={isEdit && !isDirty}>
          {submitLabel ?? (isEdit ? 'Save changes' : 'Create project')}
        </GradientButton>
      </div>
    </form>
  )
}

export default ProjectForm
