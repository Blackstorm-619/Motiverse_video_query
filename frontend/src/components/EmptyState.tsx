import type { ReactNode } from 'react'
import type { Example } from '../api'

interface Props {
  examples: Example[]
  busy: boolean
  composer: ReactNode
  onPick: (query: string) => void
}

export function EmptyState({ examples, busy, composer, onPick }: Props) {
  return (
    <div className="empty">
      <h1 className="empty-title">What footage are you looking for?</h1>
      <p className="empty-sub">
        Describe a dashcam event in plain English. You will see the filters it becomes, then the matching videos.
      </p>
      {composer}
      {examples.length > 0 && (
        <div className="examples" aria-label="Example queries">
          {examples.map((ex) => (
            <button
              key={ex.query}
              type="button"
              className="example"
              title={ex.highlights}
              disabled={busy}
              onClick={() => onPick(ex.query)}
            >
              {ex.query}
            </button>
          ))}
        </div>
      )}
      <p className="empty-foot">MotiveVerse AI Hackathon 2025, 2nd place. The sample data is synthetic.</p>
    </div>
  )
}
