import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getExamples, getHealth, runQuery, type Example, type Health } from './api'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { Header } from './components/Header'
import { Turn, type TurnData, type TurnStatus } from './components/Turn'

const DEFAULT_MAX_CHARS = 300

const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

export default function App() {
  const [draft, setDraft] = useState('')
  const [turns, setTurns] = useState<TurnData[]>([])
  const [health, setHealth] = useState<Health | null>(null)
  const [offline, setOffline] = useState(false)
  const [examples, setExamples] = useState<Example[]>([])
  const inFlight = useRef<AbortController | null>(null)
  const nextId = useRef(1)
  const scrollTarget = useRef<number | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getHealth(controller.signal)
      .then((h) => setHealth(h))
      .catch((err) => {
        if (!(err instanceof DOMException)) setOffline(true)
      })
    getExamples(controller.signal)
      .then(setExamples)
      .catch(() => {
        /* examples are optional; the status pill already reports an offline API */
      })
    return () => controller.abort()
  }, [])

  // Bring a newly asked query to the top of the view, like a chat.
  useEffect(() => {
    const id = scrollTarget.current
    if (id === null) return
    scrollTarget.current = null
    document.getElementById(`turn-${id}`)?.scrollIntoView({
      behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      block: 'start',
    })
  }, [turns])

  const setStatus = (id: number, status: TurnStatus) =>
    setTurns((all) => all.map((t) => (t.id === id ? { ...t, status } : t)))

  const run = useCallback(async (id: number, query: string) => {
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    try {
      const result = await runQuery(query, controller.signal)
      setStatus(id, { state: 'done', result })
      setOffline(false)
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      const error = err instanceof ApiError ? err : new ApiError(0, 'client_error', String(err))
      setStatus(id, { state: 'error', error })
      if (error.code === 'network_error') setOffline(true)
    } finally {
      if (inFlight.current === controller) inFlight.current = null
    }
  }, [])

  const busy = turns.some((t) => t.status.state === 'loading')

  const ask = (text: string) => {
    const query = text.trim()
    if (!query || busy) return
    const id = nextId.current++
    scrollTarget.current = id
    setTurns((all) => [...all, { id, query, status: { state: 'loading' } }])
    setDraft('')
    void run(id, query)
  }

  const retry = (turn: TurnData) => {
    if (busy) return
    setStatus(turn.id, { state: 'loading' })
    void run(turn.id, turn.query)
  }

  const stop = () => {
    inFlight.current?.abort()
    inFlight.current = null
    setTurns((all) => all.map((t) => (t.status.state === 'loading' ? { ...t, status: { state: 'stopped' } } : t)))
  }

  const clear = () => {
    inFlight.current?.abort()
    inFlight.current = null
    setTurns([])
    setDraft('')
    window.scrollTo({ top: 0 })
  }

  const composer = (
    <Composer
      value={draft}
      maxChars={health?.max_query_chars ?? DEFAULT_MAX_CHARS}
      busy={busy}
      autoFocus
      onChange={setDraft}
      onSubmit={ask}
      onStop={stop}
    />
  )

  const started = turns.length > 0

  return (
    <div className="app">
      <Header health={health} offline={offline} showClear={started} onClear={clear} />
      {started ? (
        <>
          <main className="thread">
            {turns.map((turn) => (
              <Turn key={turn.id} turn={turn} onRetry={retry} />
            ))}
          </main>
          <div className="dock">
            <div className="dock-inner">{composer}</div>
          </div>
        </>
      ) : (
        <main className="home">
          <EmptyState examples={examples} busy={busy} composer={composer} onPick={ask} />
        </main>
      )}
    </div>
  )
}
