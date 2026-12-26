import type { FormEvent } from 'react'
import type { Example, Health } from '../api'

interface Props {
  query: string
  maxChars: number
  loading: boolean
  compact: boolean
  health: Health | null
  healthError: boolean
  examples: Example[]
  onQueryChange: (value: string) => void
  onSubmit: (query: string) => void
}

function HealthPill({ health, failed }: { health: Health | null; failed: boolean }) {
  if (failed) {
    return (
      <p className="pill pill-off" role="status">
        <span className="pill-dot" aria-hidden="true" />
        API offline
      </p>
    )
  }
  if (!health) return <p className="pill pill-pending" aria-hidden="true" />
  const parser = health.parser === 'bedrock' ? 'Claude on Bedrock' : 'Offline stub parser'
  return (
    <p className="pill" role="status" title={`Data: ${health.data_source}${health.model ? `\nModel: ${health.model}` : ''}`}>
      <span className="pill-dot" aria-hidden="true" />
      {health.data_rows.toLocaleString()} videos
      <span className={`pill-badge pill-${health.parser}`}>{parser}</span>
    </p>
  )
}

export function SearchHeader(props: Props) {
  const { query, maxChars, loading, compact, health, healthError, examples } = props
  const length = query.trim().length
  const canSearch = length > 0 && length <= maxChars && !loading

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (canSearch) props.onSubmit(query)
  }

  return (
    <header className={compact ? 'search compact' : 'search'}>
      <div className="search-top">
        <div>
          <h1>Ask the dashcam archive</h1>
          <p className="tagline">Describe the footage in plain English and watch it become filters.</p>
        </div>
        <HealthPill health={health} failed={healthError} />
      </div>

      <form className="query-form" onSubmit={submit} role="search">
        <label htmlFor="query" className="visually-hidden">Describe the videos you want</label>
        <div className="query-box">
          <input
            id="query"
            type="text"
            value={query}
            maxLength={maxChars}
            autoComplete="off"
            spellCheck={false}
            placeholder="e.g. Red light violations in heavy rain"
            aria-describedby="query-count"
            onChange={(e) => props.onQueryChange(e.target.value)}
          />
          <span id="query-count" className="counter" aria-live="polite">
            {query.length}/{maxChars}
          </span>
        </div>
        <button type="submit" disabled={!canSearch}>
          {loading ? <span className="spinner" aria-label="Searching" /> : 'Search'}
        </button>
      </form>

      {examples.length > 0 && (
        <div className="examples">
          <span className="examples-label">Try</span>
          <ul>
            {examples.map((ex) => (
              <li key={ex.query}>
                <button
                  type="button"
                  className="example"
                  title={`Shows: ${ex.highlights}`}
                  disabled={loading}
                  onClick={() => props.onSubmit(ex.query)}
                >
                  {ex.query}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </header>
  )
}
