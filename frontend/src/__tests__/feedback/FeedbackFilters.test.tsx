import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { FeedbackFilters } from '@/components/feedback/FeedbackFilters'
import { filtersFromSearchParams, filtersToSearchParams } from '@/components/feedback/filterUtils'
import { StarRating } from '@/components/feedback/StarRating'
import type { FeedbackFilters as FeedbackFiltersValue } from '@/types'

describe('FeedbackFilters', () => {
  it('debounces search and resets to page 1', async () => {
    const onChange = vi.fn<(f: FeedbackFiltersValue) => void>()
    const user = userEvent.setup()
    render(<FeedbackFilters value={{ page: 3, status: 'new' }} onChange={onChange} />)

    await user.type(screen.getByRole('searchbox', { name: 'Search feedback' }), 'login')
    expect(onChange).not.toHaveBeenCalled()

    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1))
    expect(onChange).toHaveBeenCalledWith({ page: 1, status: 'new', q: 'login' })
  })

  it('updates date filters', async () => {
    const onChange = vi.fn<(f: FeedbackFiltersValue) => void>()
    const user = userEvent.setup()
    render(<FeedbackFilters value={{ page: 2 }} onChange={onChange} />)

    await user.type(screen.getByLabelText('From'), '2026-01-15')
    expect(onChange).toHaveBeenLastCalledWith({ page: 1, from: '2026-01-15' })
  })

  it('clears all filters', async () => {
    const onChange = vi.fn<(f: FeedbackFiltersValue) => void>()
    const user = userEvent.setup()
    render(
      <FeedbackFilters
        value={{ page: 2, page_size: 20, status: 'done', category: 'bug', q: 'crash' }}
        onChange={onChange}
      />,
    )
    expect(screen.getByRole('searchbox')).toHaveValue('crash')

    await user.click(screen.getByRole('button', { name: /clear filters/i }))
    expect(onChange).toHaveBeenCalledWith({ page: 1, page_size: 20 })
    expect(screen.getByRole('searchbox')).toHaveValue('')
  })

  it('hides "clear filters" when nothing is active', () => {
    render(<FeedbackFilters value={{ page: 1 }} onChange={() => undefined} />)
    expect(screen.queryByRole('button', { name: /clear filters/i })).not.toBeInTheDocument()
  })
})

describe('filter URL helpers', () => {
  it('round-trips and sanitizes search params', () => {
    const params = new URLSearchParams('status=planned&category=nope&rating=9&tag_id=4&q=%20x%20&page=2&from=bad')
    const filters = filtersFromSearchParams(params)
    expect(filters).toMatchObject({ status: 'planned', tag_id: 4, q: 'x', page: 2 })
    expect(filters.category).toBeUndefined()
    expect(filters.rating).toBeUndefined()
    expect(filters.from).toBeUndefined()
    expect(filtersToSearchParams(filters).toString()).toBe('status=planned&tag_id=4&q=x&page=2')
  })
})

describe('StarRating', () => {
  it('supports keyboard and clearing', async () => {
    const onChange = vi.fn<(v: number | null) => void>()
    const user = userEvent.setup()
    const { rerender } = render(<StarRating value={null} onChange={onChange} />)

    screen.getByRole('radiogroup').focus()
    await user.keyboard('{ArrowRight}')
    expect(onChange).toHaveBeenLastCalledWith(1)

    rerender(<StarRating value={3} onChange={onChange} />)
    await user.keyboard('{Delete}')
    expect(onChange).toHaveBeenLastCalledWith(null)

    await user.click(screen.getByRole('radio', { name: '3 stars' }))
    expect(onChange).toHaveBeenLastCalledWith(null)
    await user.click(screen.getByRole('button', { name: 'Clear' }))
    expect(onChange).toHaveBeenLastCalledWith(null)
  })
})
