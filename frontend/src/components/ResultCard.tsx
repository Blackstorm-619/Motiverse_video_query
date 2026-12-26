import type { ResultRow } from '../api'
import { cellItems, inclusionFilters, isMatched } from '../filters'

export type Filters = ReturnType<typeof inclusionFilters>

// Shown on every card; any other filtered column gets its own row.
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

function Values({ row, column, filters, empty = 'None' }: {
  row: ResultRow
  column: string
  filters: Filters
  empty?: string
}) {
  const items = cellItems(row[column])
  if (items.length === 0) return <span className="val val-empty">{empty}</span>
  return (
    <>
      {items.map((item, i) => {
        const hit = isMatched(filters, column, item)
        return (
          <span key={`${item}-${i}`} className={hit ? 'val val-hit' : 'val'}>
            {item}
            {hit && <span className="sr-only"> (matches filter)</span>}
          </span>
        )
      })}
    </>
  )
}

export function ResultCard({ row, filters }: { row: ResultRow; filters: Filters }) {
  const extra = filters.filter(([key]) => !CARD_COLUMNS.has(key) && key in row)
  const place = [row.city, row.state].filter(Boolean).join(', ')
  const when = typeof row.event_timestamp === 'string' ? row.event_timestamp : null
  const hasCollision = cellItems(row.collision_type).length > 0

  return (
    <article className="result">
      <header className="result-head">
        <span className="camera-id">{row.camera_media_id}</span>
        <span className="result-meta">{[place, when].filter(Boolean).join(', ')}</span>
      </header>
      <div className="result-event">
        <Values row={row} column="event_type" filters={filters} empty="Unlabeled event" />
        {hasCollision && <Values row={row} column="collision_type" filters={filters} />}
      </div>
      <dl className="fields">
        <div className="field">
          <dt>Weather</dt>
          <dd><Values row={row} column="weather" filters={filters} /></dd>
        </div>
        <div className="field">
          <dt>Terrain</dt>
          <dd><Values row={row} column="terrain" filters={filters} /></dd>
        </div>
        <div className="field field-wide">
          <dt>Vehicles</dt>
          <dd><Values row={row} column="vehicles_seen_with_color" filters={filters} empty="None recorded" /></dd>
        </div>
        <div className="field field-wide">
          <dt>Hit</dt>
          <dd><Values row={row} column="objects_hit" filters={filters} empty="Nothing" /></dd>
        </div>
        {extra.map(([key]) => (
          <div key={key} className="field field-wide">
            <dt>{LABELS[key] ?? key}</dt>
            <dd><Values row={row} column={key} filters={filters} /></dd>
          </div>
        ))}
      </dl>
    </article>
  )
}
