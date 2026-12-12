import { Check, Copy, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { publicFormUrl } from '@/components/projects/projectUtils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

export interface PublicLinkCopyProps {
  slug: string
  /** Inactive projects reject submissions; show a hint. */
  isActive?: boolean
  className?: string
}

async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text)
    return
  }
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.style.position = 'fixed'
  textarea.style.opacity = '0'
  document.body.appendChild(textarea)
  textarea.select()
  const ok = document.execCommand('copy')
  document.body.removeChild(textarea)
  if (!ok) throw new Error('Copy failed')
}

/** Read-only public form URL with copy + open buttons. */
export function PublicLinkCopy({ slug, isActive = true, className }: PublicLinkCopyProps) {
  const url = publicFormUrl(slug)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const timer = window.setTimeout(() => setCopied(false), 2000)
    return () => window.clearTimeout(timer)
  }, [copied])

  const handleCopy = async () => {
    try {
      await copyText(url)
      setCopied(true)
      toast.success('Link copied to clipboard')
    } catch {
      toast.error('Could not copy the link. Copy it manually instead.')
    }
  }

  return (
    <div className={cn('space-y-2', className)}>
      <div className="flex gap-2">
        <Input
          readOnly
          value={url}
          aria-label="Public feedback form URL"
          className="font-mono text-xs"
          onFocus={(e) => e.currentTarget.select()}
        />
        <Button type="button" variant="outline" size="icon" onClick={handleCopy} aria-label="Copy link">
          {copied ? <Check className="text-emerald-600" /> : <Copy />}
        </Button>
        <Button type="button" variant="outline" size="icon" asChild>
          <a href={url} target="_blank" rel="noopener noreferrer" aria-label="Open public form in a new tab">
            <ExternalLink />
          </a>
        </Button>
      </div>
      {!isActive && (
        <p className="text-xs text-amber-700 dark:text-amber-400">
          This project is inactive, so the public form is not accepting feedback.
        </p>
      )}
    </div>
  )
}

export default PublicLinkCopy
