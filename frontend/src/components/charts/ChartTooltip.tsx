export interface ChartTooltipRow {
  name: string
  value: string
  color: string
}

export interface ChartTooltipProps {
  active?: boolean
  title?: string
  rows: ChartTooltipRow[]
}

/** Tooltip body: value leads (strong), series name follows; keyed by a short line in the series colour. */
export function ChartTooltip({ active, title, rows }: ChartTooltipProps) {
  if (!active || rows.length === 0) return null
  return (
    <div className="min-w-32 rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
      {title && <div className="mb-1 text-muted-foreground">{title}</div>}
      <ul className="space-y-1">
        {rows.map((row) => (
          <li key={row.name} className="flex items-center gap-2">
            <span aria-hidden="true" className="h-0.5 w-3 rounded-full" style={{ backgroundColor: row.color }} />
            <span className="font-semibold tabular-nums">{row.value}</span>
            <span className="text-muted-foreground">{row.name}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
