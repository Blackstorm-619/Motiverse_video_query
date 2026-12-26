import type { ApiError, QueryResponse, ResultRow } from '../api'
import { cellItems, inclusionFilters, isMatched } from '../filters'

type Filters = ReturnType<typeof inclusionFilters>

// Columns shown on every card; any other filtered column is listed under "Also matched".
const CARD_COLUMNS = new Set([
  'camera_media_id',
  'event_type',
  'collision_type',
  'weather',
  'terrain',
  'vehicles_seen_with_color',
  'objects_hit',
])

const LABELS: Record<string, string> = {
  vehicle_name: 'Vehicle',
  vehicle_year: 'Year',
  extra_details: 'Details',
  road_signs: 'Signs',
  road_surface: 'Surface',
  road_type: 'Road',
  location: 'Location',
  objects_seen: 'Seen',
  street_name: 'Street',
  visibility: 'Visibility',
  road_markings: 'Markings',
  city: 'City',
  state: 'State',
}

function Values({ row, column, filters, empty = '–' }: {
  row: ResultRow
  column: string
  filters: Filters
  empty?: string
}) {
  const items = cellItems(row[column])
  if (items.length === 0) return <span className="quiet">{empty}</span>
  return (
    <>
      {items.map((item, i) => (
        <span key={`${item}-${i}`} className={isMatched(filters, column, item) ? 'chip chip-hit' : 'chip'}>
          {item}
        </span>
      ))}
    </>
  )
}

function ResultCard({ row, filters }: { row: ResultRow; filters: Filters }) {
  const extra = filters.filter(([key]) => !CARD_COLUMNS.has(key) && key in row)
  const place = [row.city, row.state].filter(Boolean).join(', ')
  return (
    <article className="card">
      <header className="card-head">
        <span className="camera-id">{row.camera_media_id}</span>
        <span className="card-meta">{[place, row.event_timestamp].filter(Boolean).join('  /  ')}</span>
      </header>
      <div className="card-event">
        <Values row={row} column="event_type" filters={filters} />
        {cellItems(row.collision_type).length > 0 && (
          <Values row={row} column="collision_type" filters={filters} />
        )}
      </div>
      <dl className="card-fields">
        <div>
          <dt>Weather</dt>
          <dd><Values row={row} column="weather" filters={filters} /></dd>
        </div>
        <div>
          <dt>Terrain</dt>
          <dd><Values row={row} column="terrain" filters={filters} /></dd>
        </div>
        <div className="wide">
          <dt>Vehicles</dt>
          <dd><Values row={row} column="vehicles_seen_with_color" filters={filters} empty="None recorded" /></dd>
        </div>
        <div className="wide">
          <dt>Hit</dt>
          <dd><Values row={row} column="objects_hit" filters={filters} empty="Nothing" /></dd>
        </div>
        {extra.map(([key]) => (
          <div key={key} className="wide">
            <dt>{LABELS[key] ?? key}</dt>
            <dd><Values row={row} column={key} filters={filters} /></dd>
          </div>
        ))}
      </dl>
    </article>
  )
}

export function ResultsPanel({ result }: { result: QueryResponse }) {
  const filters = inclusionFilters(result.final_filter)
  const noun = result.count === 1 ? 'video' : 'videos'
  return (
    <section className="panel results" aria-labelledby="results-title">
      <div className="results-head">
        <h2 id="results-title" className="panel-title">
          <span className="match-count">{result.count}</span> matching {noun}
          <span className="quiet"> of {result.total_rows}</span>
        </h2>
        <span className="latency">{Math.round(result.latency_ms)} ms</span>
      </div>
      {result.count === 0 ? (
        <div className="empty">
          <p>No videos match all of these filters.</p>
          <p className="quiet">Remove a condition from your query, or try one of the examples.</p>
        </div>
      ) : (
        <>
          <div className="cards">
            {result.results.map((row) => (
              <ResultCard key={String(row.camera_media_id)} row={row} filters={filters} />
            ))}
          </div>
          {result.returned < result.count && (
            <p className="quiet more">Showing the first {result.returned} of {result.count} matches.</p>
          )}
        </>
      )}
    </section>
  )
}

export function ResultsSkeleton() {
  return (
    <section className="panel results" aria-busy="true" aria-label="Loading results">
      <div className="results-head">
        <div className="skeleton skeleton-line" style={{ width: 180 }} />
      </div>
      <div className="cards">
        {[0, 1, 2].map((i) => (
          <div key={i} className="card card-skeleton">
            <div className="skeleton skeleton-line" style={{ width: '45%' }} />
            <div className="skeleton skeleton-line" style={{ width: '70%' }} />
            <div className="skeleton" style={{ height: 64 }} />
          </div>
        ))}
      </div>
    </section>
  )
}

const HINTS: Record<string, string> = {
  network_error: 'Start the backend with video-query-api (or scripts/dev.ps1), then search again.',
  llm_not_configured: 'Add AWS credentials for Bedrock, or set QUERY_PARSER=stub to run offline.',
  llm_timeout: 'The language model is slow right now. Search again in a moment.',
  llm_unavailable: 'Search again in a moment.',
  llm_refused: 'Rephrase the query and search again.',
  llm_bad_output: 'Search again, or rephrase the query.',
}

export function ErrorPanel({ error }: { error: ApiError }) {
  return (
    <section className="panel error-panel" role="alert">
      <h2 className="panel-title">The search did not run</h2>
      <p className="error-line">
        <code className="error-code">{error.code}</code>
        {error.status > 0 && <span className="quiet">HTTP {error.status}</span>}
      </p>
      <p>{error.message}</p>
      {HINTS[error.code] && <p className="quiet">{HINTS[error.code]}</p>}
    </section>
  )
}
