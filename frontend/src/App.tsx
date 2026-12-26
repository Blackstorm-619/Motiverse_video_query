import { useEffect, useRef, useState } from 'react'
import { ApiError, getExamples, getHealth, runQuery, type Example, type Health, type QueryResponse } from './api'
import { PipelinePanel, PipelineSkeleton } from './components/PipelinePanel'
import { ErrorPanel, ResultsPanel, ResultsSkeleton } from './components/ResultsPanel'
import { SearchHeader } from './components/SearchHeader'

type View =
  | { state: 'idle' }
  | { state: 'loading' }
  | { state: 'done'; result: QueryResponse }
  | { state: 'error'; error: ApiError }

const DEFAULT_MAX_CHARS = 300

export default function App() {
  const [query, setQuery] = useState('')
  const [view, setView] = useState<View>({ state: 'idle' })
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState(false)
  const [examples, setExamples] = useState<Example[]>([])
  const inFlight = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getHealth(controller.signal)
      .then((h) => setHealth(h))
      .catch((err) => {
        if (!(err instanceof DOMException)) setHealthError(true)
      })
    getExamples(controller.signal)
      .then(setExamples)
      .catch(() => {
        /* examples are optional; the pill already reports an offline API */
      })
    return () => controller.abort()
  }, [])

  const search = async (text: string) => {
    const trimmed = text.trim()
    if (!trimmed) return
    setQuery(trimmed)
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    setView({ state: 'loading' })
    try {
      const result = await runQuery(trimmed, controller.signal)
      setView({ state: 'done', result })
      setHealthError(false)
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      const error = err instanceof ApiError ? err : new ApiError(0, 'client_error', String(err))
      setView({ state: 'error', error })
      if (error.code === 'network_error') setHealthError(true)
    } finally {
      if (inFlight.current === controller) inFlight.current = null
    }
  }

  const hasOutput = view.state !== 'idle'

  return (
    <div className="page">
      <SearchHeader
        query={query}
        maxChars={health?.max_query_chars ?? DEFAULT_MAX_CHARS}
        loading={view.state === 'loading'}
        compact={hasOutput}
        health={health}
        healthError={healthError}
        examples={examples}
        onQueryChange={setQuery}
        onSubmit={search}
      />

      {hasOutput && (
        <main className="workspace">
          {view.state === 'loading' && (
            <>
              <PipelineSkeleton />
              <ResultsSkeleton />
            </>
          )}
          {view.state === 'done' && (
            <>
              <PipelinePanel result={view.result} />
              <ResultsPanel result={view.result} />
            </>
          )}
          {view.state === 'error' && <ErrorPanel error={view.error} />}
        </main>
      )}

      <footer className="footer">
        <p>
          MotiveVerse AI Hackathon, 2nd place. Sample data is synthetic.
        </p>
      </footer>
    </div>
  )
}
