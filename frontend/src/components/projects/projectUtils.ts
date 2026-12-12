/** Turn arbitrary text into a URL slug (`^[a-z0-9]+(?:-[a-z0-9]+)*$`). */
export function slugify(value: string): string {
  return value
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 120)
    .replace(/-+$/g, '')
}

/** Public feedback form URL for a project slug. */
export function publicFormUrl(slug: string): string {
  return `${window.location.origin}/f/${slug}`
}
