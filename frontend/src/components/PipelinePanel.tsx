import type { ReactNode } from 'react'
import type { QueryResponse } from '../api'
import { filterTags, type FilterTag } from '../filters'
import { JsonView } from './JsonView'

const PARSER_LABEL: Record<string, string> = {
  stub: 'Offline keyword parser',
  bedrock: 'Claude on Bedrock',
}

function Stage({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <li className="stage">
      <span className="stage-node" aria-hidden="true" />
      <div className="stage-head">
        <h3>{title}</h3>
        {aside}
      </div>
      <div className="stage-body">{children}</div>
    </li>
  )
}

function Tag({ tag }: { tag: FilterTag }) {
  const classes = ['tag']
  if (tag.exclusion) classes.push('tag-exclude')
  if (tag.origin === 'corrected') classes.push('tag-corrected')
  if (tag.origin === 'removed') classes.push('tag-removed')
  const status =
    tag.origin === 'removed'
      ? 'removed by a correction'
      : tag.origin === 'corrected'
        ? 'set by a correction'
        : undefined
  return (
    <li className={classes.join(' ')} title={status}>
      <span className="tag-key">{tag.key}</span>
      <span className="tag-op">{tag.exclusion ? '≠' : '='}</span>
      <span className="tag-values">
        {tag.values.map((v) => (
          <span key={v} className="tag-value">{v}</span>
        ))}
      </span>
      {status && <span className="visually-hidden"> ({status})</span>}
    </li>
  )
}

function Legend({ tags }: { tags: FilterTag[] }) {
  const items: Array<[string, string]> = []
  if (tags.some((t) => t.origin === 'corrected')) items.push(['legend-corrected', 'set by a correction'])
  if (tags.some((t) => t.exclusion && t.origin !== 'removed')) items.push(['legend-exclude', 'excluded'])
  if (tags.some((t) => t.origin === 'removed')) items.push(['legend-removed', 'removed by a correction'])
  if (items.length === 0) return null
  return (
    <ul className="legend" aria-hidden="true">
      {items.map(([cls, label]) => (
        <li key={cls} className={cls}>{label}</li>
      ))}
    </ul>
  )
}

export function PipelinePanel({ result }: { result: QueryResponse }) {
  const tags = filterTags(result.raw_filter, result.final_filter)
  const applied = tags.filter((t) => t.origin !== 'removed')
  const removed = tags.filter((t) => t.origin === 'removed')

  return (
    <section className="panel pipeline" aria-labelledby="pipeline-title">
      <h2 id="pipeline-title" className="panel-title">How the query was read</h2>
      {/* Keyed by query so the path draws in again for each new result. */}
      <ol className="path" key={result.query + result.latency_ms}>
        <Stage title="Query">
          <p className="query-quote">“{result.query}”</p>
        </Stage>

        <Stage
          title="Parser output"
          aside={<span className="badge">{PARSER_LABEL[result.parser] ?? result.parser}</span>}
        >
          <JsonView value={result.raw_filter} />
        </Stage>

        <Stage
          title="Corrections"
          aside={
            result.corrections.length > 0 && (
              <span className="count-amber">{result.corrections.length} fired</span>
            )
          }
        >
          {result.corrections.length === 0 && result.notes.length === 0 ? (
            <p className="quiet">None needed. The parser's filter was used as is.</p>
          ) : (
            <ul className="corrections">
              {result.corrections.map((c) => (
                <li key={c.rule} className="correction">
                  <code>{c.rule}</code>
                  <span>{c.description}</span>
                </li>
              ))}
              {result.notes.map((note) => (
                <li key={note} className="note">{note}</li>
              ))}
            </ul>
          )}
        </Stage>

        <Stage title="Applied filter">
          {applied.length === 0 ? (
            <p className="quiet">No conditions: every video matches.</p>
          ) : (
            <ul className="tags">
              {applied.map((t) => <Tag key={t.key} tag={t} />)}
            </ul>
          )}
          {removed.length > 0 && (
            <ul className="tags tags-removed" aria-label="Removed by corrections">
              {removed.map((t) => <Tag key={t.key} tag={t} />)}
            </ul>
          )}
          <Legend tags={tags} />
        </Stage>
      </ol>
    </section>
  )
}

export function PipelineSkeleton() {
  return (
    <section className="panel pipeline" aria-busy="true" aria-label="Reading the query">
      <h2 className="panel-title">How the query was read</h2>
      <ol className="path path-static">
        {[72, 120, 56, 88].map((height, i) => (
          <li key={i} className="stage">
            <span className="stage-node" aria-hidden="true" />
            <div className="skeleton skeleton-line" style={{ width: `${40 + i * 12}%` }} />
            <div className="skeleton" style={{ height }} />
          </li>
        ))}
      </ol>
    </section>
  )
}
