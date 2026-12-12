import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { CheckCircle2, MessageSquareOff, Send } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { useParams } from 'react-router-dom'

import { GlassCard } from '@/components/common/GlassCard'
import { GradientButton } from '@/components/common/GradientButton'
import { MeshBackground } from '@/components/common/MeshBackground'
import { PageWrapper } from '@/components/common/PageWrapper'
import { FeedbackFormFields } from '@/components/feedback/FeedbackFormFields'
import {
  feedbackFormDefaults,
  feedbackFormSchema,
  toFeedbackCreate,
  type FeedbackFormValues,
} from '@/components/feedback/feedbackFormSchema'
import { Skeleton } from '@/components/ui/skeleton'
import { getErrorMessage } from '@/services/api'
import { feedbackService } from '@/services/feedbackService'
import { projectService } from '@/services/projectService'
import type { FeedbackCreate } from '@/types'

/** Public submission body: FeedbackCreate + optional honeypot field. */
interface PublicFeedbackCreate extends FeedbackCreate {
  website?: string
}

const RATE_LIMIT_MESSAGE = "You're sending feedback too quickly, please try again in a minute"

function submitErrorMessage(err: unknown): string {
  if (isAxiosError(err) && err.response?.status === 429) return RATE_LIMIT_MESSAGE
  return getErrorMessage(err)
}

function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <MeshBackground />
      <PageWrapper className="w-full max-w-xl">{children}</PageWrapper>
      <footer className="mt-8 text-xs text-muted-foreground">
        Powered by <span className="font-semibold text-foreground">FeedbackHub</span>
      </footer>
    </div>
  )
}

export default function PublicFeedbackPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const [submitted, setSubmitted] = useState(false)
  const [honeypot, setHoneypot] = useState('')

  const projectQuery = useQuery({
    queryKey: ['public-project', slug],
    queryFn: () => projectService.getPublic(slug),
    enabled: slug !== '',
    retry: false,
  })

  const form = useForm<FeedbackFormValues>({
    resolver: zodResolver(feedbackFormSchema),
    defaultValues: feedbackFormDefaults,
  })

  const submit = useMutation({
    mutationFn: (body: PublicFeedbackCreate) => feedbackService.submitPublic(slug, body),
    onSuccess: () => {
      setSubmitted(true)
      form.reset(feedbackFormDefaults)
      setHoneypot('')
    },
  })

  const onSubmit = form.handleSubmit((values) => {
    const body: PublicFeedbackCreate = toFeedbackCreate(values)
    if (honeypot !== '') body.website = honeypot
    submit.mutate(body)
  })

  if (projectQuery.isPending && slug !== '') {
    return (
      <Shell>
        <GlassCard hoverable={false} className="space-y-4 p-8" aria-busy="true">
          <Skeleton className="h-7 w-2/3" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-10 w-32" />
        </GlassCard>
      </Shell>
    )
  }

  const project = projectQuery.data
  if (!project) {
    const notFound =
      slug === '' || (isAxiosError(projectQuery.error) && projectQuery.error.response?.status === 404)
    return (
      <Shell>
        <GlassCard hoverable={false} className="flex flex-col items-center gap-3 p-8 text-center">
          <div className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
            <MessageSquareOff className="size-6" aria-hidden="true" />
          </div>
          <h1 className="text-xl font-semibold">
            {notFound ? "This feedback page doesn't exist or is closed" : 'Something went wrong'}
          </h1>
          <p className="text-sm text-muted-foreground">
            {notFound
              ? 'Please check the link you were given.'
              : getErrorMessage(projectQuery.error)}
          </p>
        </GlassCard>
      </Shell>
    )
  }

  if (submitted) {
    return (
      <Shell>
        <GlassCard hoverable={false} className="flex flex-col items-center gap-4 p-8 text-center">
          <div className="flex size-14 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600">
            <CheckCircle2 className="size-8" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h1 className="text-2xl font-bold tracking-tight">Thank you!</h1>
            <p className="text-sm text-muted-foreground">
              Your feedback has been sent to the {project.name} team.
            </p>
          </div>
          <GradientButton
            onClick={() => {
              submit.reset()
              setSubmitted(false)
            }}
          >
            Send another
          </GradientButton>
        </GlassCard>
      </Shell>
    )
  }

  return (
    <Shell>
      <GlassCard hoverable={false} className="p-6 sm:p-8">
        <header className="mb-6 space-y-1">
          <p className="text-xs font-semibold tracking-wider text-violet-600 uppercase dark:text-violet-400">
            Share your feedback
          </p>
          <h1 className="text-2xl font-bold tracking-tight">{project.name}</h1>
          {project.description && (
            <p className="text-sm whitespace-pre-wrap text-muted-foreground">{project.description}</p>
          )}
        </header>

        <form onSubmit={onSubmit} noValidate className="space-y-6">
          <FeedbackFormFields form={form} idPrefix="public-feedback" disabled={submit.isPending} />

          {/* Honeypot: hidden from humans, bots tend to fill it. */}
          <div aria-hidden="true" className="absolute -left-[10000px] h-px w-px overflow-hidden">
            <label htmlFor="public-feedback-website">Website</label>
            <input
              id="public-feedback-website"
              type="text"
              name="website"
              tabIndex={-1}
              autoComplete="off"
              value={honeypot}
              onChange={(e) => setHoneypot(e.target.value)}
            />
          </div>

          {submit.isError && (
            <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {submitErrorMessage(submit.error)}
            </p>
          )}

          <GradientButton type="submit" size="lg" fullWidth loading={submit.isPending}>
            {!submit.isPending && <Send className="size-4" aria-hidden="true" />}
            {submit.isPending ? 'Sending…' : 'Send feedback'}
          </GradientButton>
        </form>
      </GlassCard>
    </Shell>
  )
}
