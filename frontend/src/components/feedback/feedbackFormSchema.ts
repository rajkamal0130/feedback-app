import { z } from 'zod'

import { FEEDBACK_CATEGORIES, type FeedbackCategory, type FeedbackCreate } from '@/types'

export const TITLE_MAX = 200
export const MESSAGE_MAX = 5000
export const NAME_MAX = 100

/** Shared validation for the public form and the manual "Add feedback" dialog. */
export const feedbackFormSchema = z.object({
  title: z
    .string()
    .trim()
    .min(1, 'Please add a short title')
    .max(TITLE_MAX, `Title must be at most ${TITLE_MAX} characters`),
  message: z
    .string()
    .trim()
    .min(1, 'Please describe your feedback')
    .max(MESSAGE_MAX, `Message must be at most ${MESSAGE_MAX} characters`),
  category: z.enum(FEEDBACK_CATEGORIES as [FeedbackCategory, ...FeedbackCategory[]]),
  rating: z.number().int().min(1).max(5).nullable(),
  submitter_name: z.string().trim().max(NAME_MAX, `Name must be at most ${NAME_MAX} characters`),
  submitter_email: z.union([z.literal(''), z.email('Please enter a valid email address')]),
})

export type FeedbackFormValues = z.infer<typeof feedbackFormSchema>

export const feedbackFormDefaults: FeedbackFormValues = {
  title: '',
  message: '',
  category: 'other',
  rating: null,
  submitter_name: '',
  submitter_email: '',
}

/** Convert validated form values into the API request body. */
export function toFeedbackCreate(values: FeedbackFormValues): FeedbackCreate {
  return {
    title: values.title.trim(),
    message: values.message.trim(),
    category: values.category,
    rating: values.rating,
    submitter_name: values.submitter_name.trim() || null,
    submitter_email: values.submitter_email.trim() || null,
  }
}
