// Typed client for the FastAPI backend. All paths are relative; Vite proxies /api in dev.

export type Scalar = string | number
export type ExclusionValue = Record<string, Scalar | Scalar[]>
export type FilterValue = Scalar | Scalar[] | ExclusionValue
export type MetadataFilter = Record<string, FilterValue>

export type Cell = string | number | string[] | null
export type ResultRow = Record<string, Cell>

export interface Health {
  status: string
  version: string
  parser: 'stub' | 'bedrock' | string
  model: string | null
  data_source: string
  data_rows: number
  max_query_chars: number
}

export interface Example {
  query: string
  highlights: string
}

export interface Correction {
  rule: string
  description: string
}

export interface QueryResponse {
  query: string
  parser: string
  raw_filter: unknown
  final_filter: MetadataFilter
  corrections: Correction[]
  notes: string[]
  count: number
  returned: number
  total_rows: number
  latency_ms: number
  results: ResultRow[]
}

/** A failed request, carrying the API's structured error code and message. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ApiError(0, 'network_error', 'Could not reach the API.')
  }

  if (response.ok) return (await response.json()) as T

  let code = `http_${response.status}`
  let message = response.statusText || 'Request failed.'
  try {
    const body = await response.json()
    if (body?.error?.code) {
      code = String(body.error.code)
      message = String(body.error.message ?? message)
    }
  } catch {
    // Non-JSON 502/504 comes from the dev proxy when the backend is not running.
    if (response.status === 502 || response.status === 504) {
      throw new ApiError(0, 'network_error', 'Could not reach the API.')
    }
  }
  throw new ApiError(response.status, code, message)
}

export const getHealth = (signal?: AbortSignal) => request<Health>('/api/health', { signal })

export const getExamples = (signal?: AbortSignal) => request<Example[]>('/api/examples', { signal })

export const runQuery = (query: string, signal?: AbortSignal) =>
  request<QueryResponse>('/api/query', {
    method: 'POST',
    body: JSON.stringify({ query, limit: 60 }),
    signal,
  })
