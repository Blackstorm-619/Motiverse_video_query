// Helpers for reading metadata filters and matching them against result rows.
// The matching mirrors the backend's rules closely enough to highlight values;
// the backend remains the source of truth for which rows match.

import type { Cell, FilterValue, MetadataFilter } from './api'

const EXCLUSION_OPS = ['$ne', 'not', '$not', 'exclude']
const VEHICLE_COLUMNS = new Set(['vehicles_seen_with_color', 'objects_hit'])

export interface FilterTag {
  key: string
  values: string[]
  exclusion: boolean
  /** How this entry relates to the parser's raw output. */
  origin: 'parser' | 'corrected' | 'removed'
}

export function isExclusion(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value) &&
    EXCLUSION_OPS.some((op) => op in value)
  )
}

export function valuesOf(value: unknown): string[] {
  if (isExclusion(value)) {
    const op = EXCLUSION_OPS.find((o) => o in value)!
    return valuesOf(value[op])
  }
  if (Array.isArray(value)) return value.map(String)
  if (value === null || value === undefined) return []
  if (typeof value === 'object') return [JSON.stringify(value)]
  return [String(value)]
}

function asFilter(raw: unknown): Record<string, unknown> {
  return typeof raw === 'object' && raw !== null && !Array.isArray(raw)
    ? (raw as Record<string, unknown>)
    : {}
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

/** Tags for the applied filter, marked by whether a correction changed them. */
export function filterTags(raw: unknown, final: MetadataFilter): FilterTag[] {
  const rawFilter = asFilter(raw)
  const tags: FilterTag[] = Object.entries(final).map(([key, value]) => ({
    key,
    values: valuesOf(value),
    exclusion: isExclusion(value),
    origin: key in rawFilter && same(rawFilter[key], value) ? 'parser' : 'corrected',
  }))
  for (const [key, value] of Object.entries(rawFilter)) {
    if (!(key in final)) {
      tags.push({ key, values: valuesOf(value), exclusion: isExclusion(value), origin: 'removed' })
    }
  }
  return tags
}

/** Tags for the parser's raw output, or null when it is not a JSON object. */
export function rawTags(raw: unknown): FilterTag[] | null {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return null
  return Object.entries(raw as Record<string, unknown>).map(([key, value]) => ({
    key,
    values: valuesOf(value),
    exclusion: isExclusion(value),
    origin: 'parser',
  }))
}

/** Cell contents as a list of display strings. */
export function cellItems(cell: Cell | undefined): string[] {
  if (cell === null || cell === undefined) return []
  if (Array.isArray(cell)) return cell
  const text = String(cell).trim()
  return text ? [text] : []
}

function itemMatches(column: string, item: string, wanted: string): boolean {
  const haystack = item.toLowerCase()
  const needle = wanted.toLowerCase()
  if (VEHICLE_COLUMNS.has(column)) {
    // "Silver SUV" matches "Silver Volkswagen Atlas SUV": every word must appear.
    return needle.split(/\s+/).every((word) => haystack.includes(word))
  }
  return haystack.includes(needle)
}

/** Inclusion filters only: exclusions never appear in matching rows. */
export function inclusionFilters(filter: MetadataFilter): Array<[string, string[]]> {
  return Object.entries(filter)
    .filter(([, value]) => !isExclusion(value))
    .map(([key, value]: [string, FilterValue]) => [key, valuesOf(value)])
}

/** True if this item of this column satisfies an active inclusion filter. */
export function isMatched(
  filters: Array<[string, string[]]>,
  column: string,
  item: string,
): boolean {
  const entry = filters.find(([key]) => key === column)
  return entry ? entry[1].some((wanted) => itemMatches(column, item, wanted)) : false
}
