import type { Health } from '../api'

interface Props {
  health: Health | null
  offline: boolean
  showClear: boolean
  onClear: () => void
}

function parserLabel(parser: string): string {
  if (parser === 'stub') return 'Stub parser'
  if (parser === 'bedrock') return 'Bedrock'
  return parser
}

function StatusPill({ health, offline }: { health: Health | null; offline: boolean }) {
  if (offline) {
    return (
      <span className="status status-off" role="status">
        <span className="status-dot" aria-hidden="true" />
        API offline
      </span>
    )
  }
  if (!health) {
    return (
      <span className="status" role="status">
        <span className="status-dot status-dot-wait" aria-hidden="true" />
        Connecting
      </span>
    )
  }
  const detail = health.model ? `${health.data_source}, model ${health.model}` : health.data_source
  return (
    <span className="status" role="status" title={detail}>
      <span className="status-dot status-dot-on" aria-hidden="true" />
      <span>{health.data_rows} videos</span>
      <span className="status-sep" aria-hidden="true" />
      <span className="status-parser">{parserLabel(health.parser)}</span>
    </span>
  )
}

export function Header({ health, offline, showClear, onClear }: Props) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <a className="brand" href="/" aria-label="Dashcam search, home">
          <svg className="brand-mark" viewBox="0 0 20 20" aria-hidden="true">
            <rect x="1.5" y="4" width="13" height="12" rx="3" />
            <path d="M14.5 8.5 18.5 6v8l-4-2.5" />
          </svg>
          <span>Dashcam search</span>
        </a>
        <div className="topbar-actions">
          <StatusPill health={health} offline={offline} />
          {showClear && (
            <button type="button" className="btn-ghost" onClick={onClear} aria-label="New search">
              <svg viewBox="0 0 16 16" aria-hidden="true">
                <path d="M8 3v10M3 8h10" />
              </svg>
              <span className="label">New search</span>
            </button>
          )}
        </div>
      </div>
    </header>
  )
}
