import { Controller, type UseFormReturn } from 'react-hook-form'

import { StarRating } from '@/components/feedback/StarRating'
import { MESSAGE_MAX, type FeedbackFormValues } from '@/components/feedback/feedbackFormSchema'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'
import { FEEDBACK_CATEGORIES, FEEDBACK_CATEGORY_LABELS, type FeedbackCategory } from '@/types'

export interface FeedbackFormFieldsProps {
  form: UseFormReturn<FeedbackFormValues>
  /** Prefix for element ids, so two forms can coexist on a page. */
  idPrefix: string
  disabled?: boolean
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null
  return (
    <p id={id} role="alert" className="text-xs text-destructive">
      {message}
    </p>
  )
}

/** Title, message, category, rating, name and email fields shared by the public form and manual entry. */
export function FeedbackFormFields({ form, idPrefix, disabled = false }: FeedbackFormFieldsProps) {
  const {
    register,
    control,
    watch,
    formState: { errors },
  } = form
  const messageLength = watch('message').length
  const id = (name: string) => `${idPrefix}-${name}`

  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor={id('title')}>Title</Label>
        <Input
          id={id('title')}
          placeholder="Summarize your feedback in a few words"
          aria-invalid={errors.title ? true : undefined}
          aria-describedby={errors.title ? id('title-error') : undefined}
          disabled={disabled}
          {...register('title')}
        />
        <FieldError id={id('title-error')} message={errors.title?.message} />
      </div>

      <div className="space-y-1.5">
        <div className="flex items-baseline justify-between">
          <Label htmlFor={id('message')}>Message</Label>
          <span
            className={cn(
              'text-xs tabular-nums text-muted-foreground',
              messageLength > MESSAGE_MAX && 'text-destructive',
            )}
            aria-live="polite"
          >
            {messageLength}/{MESSAGE_MAX}
          </span>
        </div>
        <Textarea
          id={id('message')}
          rows={5}
          placeholder="Tell us what's on your mind…"
          aria-invalid={errors.message ? true : undefined}
          aria-describedby={errors.message ? id('message-error') : undefined}
          disabled={disabled}
          {...register('message')}
        />
        <FieldError id={id('message-error')} message={errors.message?.message} />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={id('category')}>Category</Label>
          <Controller
            control={control}
            name="category"
            render={({ field }) => (
              <Select
                value={field.value}
                onValueChange={(v) => field.onChange(v as FeedbackCategory)}
                disabled={disabled}
              >
                <SelectTrigger id={id('category')} className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {FEEDBACK_CATEGORIES.map((c) => (
                    <SelectItem key={c} value={c}>
                      {FEEDBACK_CATEGORY_LABELS[c]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          />
        </div>
        <div className="space-y-1.5">
          <span className="text-sm leading-none font-medium">
            Rating <span className="font-normal text-muted-foreground">(optional)</span>
          </span>
          <Controller
            control={control}
            name="rating"
            render={({ field }) => (
              <StarRating value={field.value} onChange={field.onChange} disabled={disabled} />
            )}
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={id('name')}>
            Name <span className="font-normal text-muted-foreground">(optional)</span>
          </Label>
          <Input
            id={id('name')}
            autoComplete="name"
            aria-invalid={errors.submitter_name ? true : undefined}
            disabled={disabled}
            {...register('submitter_name')}
          />
          <FieldError id={id('name-error')} message={errors.submitter_name?.message} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={id('email')}>
            Email <span className="font-normal text-muted-foreground">(optional)</span>
          </Label>
          <Input
            id={id('email')}
            type="email"
            autoComplete="email"
            aria-invalid={errors.submitter_email ? true : undefined}
            aria-describedby={errors.submitter_email ? id('email-error') : undefined}
            disabled={disabled}
            {...register('submitter_email')}
          />
          <FieldError id={id('email-error')} message={errors.submitter_email?.message} />
        </div>
      </div>
    </div>
  )
}
