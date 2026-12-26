import { useEffect, useLayoutEffect, useRef, type FormEvent, type KeyboardEvent } from 'react'

interface Props {
  value: string
  maxChars: number
  busy: boolean
  autoFocus?: boolean
  onChange: (value: string) => void
  onSubmit: (value: string) => void
  onStop: () => void
}

const MAX_HEIGHT = 168

export function Composer({ value, maxChars, busy, autoFocus, onChange, onSubmit, onStop }: Props) {
  const field = useRef<HTMLTextAreaElement>(null)

  // Grow with the text, up to a few lines, then scroll.
  useLayoutEffect(() => {
    const el = field.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT)}px`
  }, [value])

  // The field is disabled during a search; hand focus back when it ends.
  const wasBusy = useRef(busy)
  useEffect(() => {
    if (wasBusy.current && !busy) field.current?.focus({ preventScroll: true })
    wasBusy.current = busy
  }, [busy])

  const canSend = value.trim().length > 0 && !busy

  const submit = (event?: FormEvent) => {
    event?.preventDefault()
    if (canSend) onSubmit(value)
  }

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit()
    }
  }

  const nearLimit = value.length > maxChars * 0.9

  return (
    <form className="composer" onSubmit={submit} role="search">
      <label htmlFor="query" className="sr-only">
        Describe the footage you want to find
      </label>
      <textarea
        id="query"
        ref={field}
        rows={1}
        value={value}
        maxLength={maxChars}
        placeholder="Describe the footage you need"
        autoFocus={autoFocus}
        autoComplete="off"
        spellCheck={false}
        disabled={busy}
        onChange={(e) => onChange(e.target.value.replace(/\n/g, ' '))}
        onKeyDown={onKeyDown}
      />
      <div className="composer-side">
        {value.length > 0 && !busy && (
          <span className={nearLimit ? 'counter counter-near' : 'counter'} aria-live="polite">
            {value.length}/{maxChars}
          </span>
        )}
        {busy ? (
          <button type="button" className="send send-stop" onClick={onStop} aria-label="Stop search">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <rect x="4.5" y="4.5" width="7" height="7" rx="1.5" />
            </svg>
          </button>
        ) : (
          <button type="submit" className="send" disabled={!canSend} aria-label="Search">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M8 13V3.5M3.5 8 8 3.5 12.5 8" />
            </svg>
          </button>
        )}
      </div>
    </form>
  )
}
