import type { FilterTag } from '../filters'

const ORIGIN_TITLE: Record<FilterTag['origin'], string | undefined> = {
  parser: undefined,
  corrected: 'Set by a correction rule',
  removed: 'Removed by a correction rule',
}

/** One filter entry as `key = value`; `≠` and rose for exclusions, amber for corrections. */
export function FilterPill({ tag }: { tag: FilterTag }) {
  const classes = ['pill']
  if (tag.exclusion) classes.push('pill-exclude')
  if (tag.origin === 'corrected') classes.push('pill-corrected')
  if (tag.origin === 'removed') classes.push('pill-removed')
  const op = tag.exclusion ? '≠' : '='
  const title = ORIGIN_TITLE[tag.origin]
  return (
    <span className={classes.join(' ')} title={title}>
      <span className="pill-key">{tag.key}</span>
      <span className="pill-op" aria-hidden="true">{op}</span>
      <span className="sr-only">{tag.exclusion ? ' is not ' : ' is '}</span>
      <span className="pill-val">{tag.values.join(', ') || '—'}</span>
      {title && <span className="sr-only"> ({title.toLowerCase()})</span>}
    </span>
  )
}
