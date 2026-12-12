import { cn } from '@/lib/utils'

/** Soft animated gradient mesh used behind auth and public pages. */
export function MeshBackground({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn('pointer-events-none fixed inset-0 -z-10 overflow-hidden', className)}>
      <div className="absolute inset-0 bg-gradient-to-br from-violet-50 via-white to-pink-50 dark:from-violet-950/40 dark:via-background dark:to-pink-950/30" />
      <div className="absolute -top-24 left-1/4 size-96 animate-pulse rounded-full bg-violet-300/40 blur-3xl" />
      <div className="absolute right-1/4 -bottom-24 size-96 animate-pulse rounded-full bg-pink-300/40 blur-3xl [animation-delay:1s]" />
      <div className="absolute top-1/3 -right-24 size-72 animate-pulse rounded-full bg-sky-200/40 blur-3xl [animation-delay:2s]" />
    </div>
  )
}
