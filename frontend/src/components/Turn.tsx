import type { ApiError, QueryResponse } from '../api'
import { inclusionFilters } from '../filters'
import { PipelineCard } from './PipelineCard'
import { ResultCard } from './ResultCard'

export type TurnStatus =
  | { state: 'loading' }
  | { state: 'done'; result: QueryResponse }
  | { state: 'error'; error: ApiError }
  | { state: 'stopped' }

export interface TurnData {
  id: number
  query: string
  status: TurnStatus
}

const HINTS: Record<string, string> = {
  network_error: 'Start the backend with scripts/dev.ps1 (or video-query-api), then try again.',
  llm_not_configured: 'Add AWS credentials for Bedrock, or set QUERY_PARSER=stub to run offline.',
  llm_timeout: 'The language model took too long. Try again in a moment.',
  llm_unavailable: 'The language model could not be reached. Try again in a moment.',
  llm_refused: 'Rephrase the query and search again.',
  llm_bad_output: 'Try again, or rephrase the query.',
  invalid_query: 'Shorten or rephrase the query and search again.',
  invalid_request: 'Shorten or rephrase the query and search again.',
}

function Thinking() {
  return (
    <div className="thinking" role="status">
      <span className="dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span className="muted">Turning your query into filters</span>
    </div>
  )
}

function ErrorCard({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  return (
    <div className="error-card" role="alert">
      <p className="error-title">The search did not run.</p>
      <p className="error-meta">
        <code>{error.code}</code>
        {error.status > 0 && <span className="muted">HTTP {error.status}</span>}
      </p>
      <p className="error-message">{error.message}</p>
      {HINTS[error.code] && <p className="muted">{HINTS[error.code]}</p>}
      <button type="button" className="btn-secondary" onClick={onRetry}>
        Try again
      </button>
    </div>
  )
}

function Answer({ result }: { result: QueryResponse }) {
  const filters = inclusionFilters(result.final_filter)
  const noun = result.count === 1 ? 'video' : 'videos'
  const ms = Math.round(result.latency_ms)

  return (
    <>
      <p className="answer-summary" aria-live="polite">
        {result.count === 0 ? (
          <>No videos match all of these filters.</>
        ) : (
          <>
            Found <strong>{result.count}</strong> matching {noun}
            <span className="muted"> of {result.total_rows}</span>
          </>
        )}
        <span className="muted"> · {ms} ms</span>
      </p>

      <PipelineCard result={result} />

      {result.count === 0 ? (
        <p className="muted zero-hint">
          Drop a condition from the query, or open the pipeline to see which filter is too narrow.
        </p>
      ) : (
        <>
          <div className="results">
            {result.results.map((row) => (
              <ResultCard key={String(row.camera_media_id)} row={row} filters={filters} />
            ))}
          </div>
          {result.returned < result.count && (
            <p className="muted more">Showing the first {result.returned} of {result.count} matches.</p>
          )}
        </>
      )}
    </>
  )
}

export function Turn({ turn, onRetry }: { turn: TurnData; onRetry: (turn: TurnData) => void }) {
  const { status } = turn
  return (
    <section className="turn" id={`turn-${turn.id}`} aria-label={`Search: ${turn.query}`}>
      <div className="bubble-row">
        <p className="bubble">{turn.query}</p>
      </div>
      <div className="answer" aria-busy={status.state === 'loading'}>
        {status.state === 'loading' && <Thinking />}
        {status.state === 'done' && <Answer result={status.result} />}
        {status.state === 'error' && <ErrorCard error={status.error} onRetry={() => onRetry(turn)} />}
        {status.state === 'stopped' && (
          <p className="muted">
            Search stopped.{' '}
            <button type="button" className="link-btn" onClick={() => onRetry(turn)}>
              Run it again
            </button>
          </p>
        )}
      </div>
    </section>
  )
}
