import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { CategoryBadge } from '@/components/feedback/CategoryBadge'
import { RatingStars } from '@/components/feedback/RatingStars'
import { StatusBadge } from '@/components/feedback/StatusBadge'
import {
  FEEDBACK_CATEGORIES,
  FEEDBACK_CATEGORY_LABELS,
  FEEDBACK_STATUSES,
  FEEDBACK_STATUS_LABELS,
} from '@/types'

describe('StatusBadge', () => {
  it.each(FEEDBACK_STATUSES.map((s) => [s, FEEDBACK_STATUS_LABELS[s]]))(
    'renders %s as "%s"',
    (status, label) => {
      render(<StatusBadge status={status} />)
      expect(screen.getByText(label)).toBeInTheDocument()
    },
  )
})

describe('CategoryBadge', () => {
  it('renders every category label', () => {
    for (const category of FEEDBACK_CATEGORIES) {
      const { unmount } = render(<CategoryBadge category={category} />)
      expect(screen.getByText(FEEDBACK_CATEGORY_LABELS[category])).toBeInTheDocument()
      unmount()
    }
  })
})

describe('RatingStars', () => {
  it('has an accessible label', () => {
    render(<RatingStars rating={3} />)
    expect(screen.getByRole('img', { name: '3 out of 5 stars' })).toBeInTheDocument()
  })

  it('shows a dash when there is no rating', () => {
    render(<RatingStars rating={null} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})
