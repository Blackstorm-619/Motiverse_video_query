import { Fragment, type ReactNode } from 'react'

// Pretty-printed JSON with keys, strings and numbers coloured. Built from tokens,
// never from HTML strings, so model output cannot inject markup.
const TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false|null)\b/g

export function JsonView({ value }: { value: unknown }) {
  const text = JSON.stringify(value, null, 2) ?? 'null'
  const parts: ReactNode[] = []
  let last = 0
  for (const match of text.matchAll(TOKEN)) {
    const index = match.index ?? 0
    if (index > last) parts.push(text.slice(last, index))
    const [whole, str, colon, num, literal] = match
    if (str && colon) {
      parts.push(
        <Fragment key={index}>
          <span className="json-key">{str}</span>
          {colon}
        </Fragment>,
      )
    } else if (str) {
      parts.push(<span key={index} className="json-string">{str}</span>)
    } else if (num) {
      parts.push(<span key={index} className="json-number">{num}</span>)
    } else if (literal) {
      parts.push(<span key={index} className="json-literal">{literal}</span>)
    } else {
      parts.push(whole)
    }
    last = index + whole.length
  }
  if (last < text.length) parts.push(text.slice(last))
  return <pre className="json">{parts}</pre>
}
