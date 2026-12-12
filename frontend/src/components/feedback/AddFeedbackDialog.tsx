import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'

import { FeedbackFormFields } from '@/components/feedback/FeedbackFormFields'
import {
  feedbackFormDefaults,
  feedbackFormSchema,
  toFeedbackCreate,
  type FeedbackFormValues,
} from '@/components/feedback/feedbackFormSchema'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { useCreateFeedback } from '@/hooks/useFeedback'
import { getErrorMessage } from '@/services/api'

export interface AddFeedbackDialogProps {
  projectId: number
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** Manual feedback entry (source = manual), e.g. from a call or email. */
export function AddFeedbackDialog({ projectId, open, onOpenChange }: AddFeedbackDialogProps) {
  const createFeedback = useCreateFeedback(projectId)
  const form = useForm<FeedbackFormValues>({
    resolver: zodResolver(feedbackFormSchema),
    defaultValues: feedbackFormDefaults,
  })

  const handleOpenChange = (next: boolean) => {
    if (!next) form.reset(feedbackFormDefaults)
    onOpenChange(next)
  }

  const onSubmit = form.handleSubmit((values) => {
    createFeedback.mutate(toFeedbackCreate(values), {
      onSuccess: () => {
        toast.success('Feedback added')
        handleOpenChange(false)
      },
      onError: (err) => toast.error(getErrorMessage(err)),
    })
  })

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Add feedback</DialogTitle>
          <DialogDescription>
            Record feedback you received elsewhere (email, calls, interviews).
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} noValidate className="space-y-6">
          <FeedbackFormFields form={form} idPrefix="add-feedback" disabled={createFeedback.isPending} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => handleOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createFeedback.isPending}>
              {createFeedback.isPending ? 'Saving…' : 'Add feedback'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
