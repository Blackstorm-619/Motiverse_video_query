import { useId, useState } from 'react'
import type { QueryResponse } from '../api'
import { filterTags, rawTags } from '../filters'
import { FilterPill } from './FilterPill'
import { JsonView } from './JsonView'

const RULE_LABELS: Record<string, string> = {
  vehicle_model: 'Vehicle model',
  vehicle_control: 'Vehicle control',
  traffic_signal: 'Traffic signal',
  negation: 'Negation',
  hit_vehicle: 'Hit vehicle',
}

function summary(result: QueryResponse): string {
  const n = Object.keys(result.final_filter).length
  const filters = `${n} ${n === 1 ? 'filter' : 'filters'}`
  const c = result.corrections.length
  if (c === 0) return `${filters}, no corrections`
  return `${filters}, ${c} ${c === 1 ? 'correction' : 'corrections'} applied`
}

export function PipelineCard({ result }: { result: QueryResponse }) {
  const corrected = result.corrections.length > 0
  const [open, setOpen] = useState(corrected || result.count === 0)
  const [showJson, setShowJson] = useState(false)
  const bodyId = useId()

  const raw = rawTags(result.raw_filter)
  const final = filterTags(result.raw_filter, result.final_filter)
  const hasExclusion = final.some((t) => t.exclusion && t.origin !== 'removed')

  return (
    <section className={corrected ? 'pipeline pipeline-corrected' : 'pipeline'}>
      <button
        type="button"
        className="pipeline-toggle"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((v) => !v)}
      >
        <span className="pipeline-title">Query pipeline</span>
        <span className={corrected ? 'pipeline-summary pipeline-summary-amber' : 'pipeline-summary'}>
          {summary(result)}
        </span>
        <svg className="chevron" viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4 6l4 4 4-4" />
        </svg>
      </button>

      <div className="pipeline-body" id={bodyId} hidden={!open}>
        <ol className="steps">
          <li className="step">
            <h3 className="step-label">
              Raw filter
              <span className="step-hint">{result.parser === 'stub' ? 'from the stub parser' : 'from the LLM'}</span>
            </h3>
            <div className="step-body">
              {raw ? (
                raw.length > 0 ? (
                  <div className="pills">
                    {raw.map((tag) => <FilterPill key={tag.key} tag={tag} />)}
                  </div>
                ) : (
                  <p className="muted">The parser found no filters in this query.</p>
                )
              ) : (
                <JsonView value={result.raw_filter} />
              )}
            </div>
          </li>

          <li className="step">
            <h3 className="step-label">Corrections</h3>
            <div className="step-body">
              {corrected ? (
                <ul className="rules">
                  {result.corrections.map((c) => (
                    <li key={c.rule} className="rule">
                      <span className="rule-name">{RULE_LABELS[c.rule] ?? c.rule}</span>
                      <span className="rule-desc">{c.description}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">None needed. The raw filter was used as is.</p>
              )}
              {result.notes.length > 0 && (
                <ul className="notes">
                  {result.notes.map((note) => <li key={note}>{note}</li>)}
                </ul>
              )}
            </div>
          </li>

          <li className="step">
            <h3 className="step-label">Final filter</h3>
            <div className="step-body">
              {final.length > 0 ? (
                <div className="pills">
                  {final.map((tag) => <FilterPill key={`${tag.key}-${tag.origin}`} tag={tag} />)}
                </div>
              ) : (
                <p className="muted">No filters, so every video matches.</p>
              )}
              {(corrected || hasExclusion) && (
                <p className="legend">
                  {hasExclusion && <span className="legend-item legend-exclude">excluded</span>}
                  {corrected && <span className="legend-item legend-corrected">set by a correction</span>}
                </p>
              )}
            </div>
          </li>
        </ol>

        <button type="button" className="link-btn" aria-expanded={showJson} onClick={() => setShowJson((v) => !v)}>
          {showJson ? 'Hide JSON' : 'Show JSON'}
        </button>
        {showJson && (
          <div className="json-pair">
            <div>
              <p className="json-label">Raw</p>
              <JsonView value={result.raw_filter} />
            </div>
            <div>
              <p className="json-label">Final</p>
              <JsonView value={result.final_filter} />
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
