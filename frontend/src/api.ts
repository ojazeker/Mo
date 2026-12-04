/** Thin typed wrapper around the existing Flask API. */

export interface Stats {
  total_cards: number
  total_creatures: number
  cards_by_type: Record<string, number>
  creatures_by_cmc: Record<string, number>
  total_tokens: number
  has_token_images: boolean
}

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText}`)
  }
  return res.json() as Promise<T>
}

export function fetchStats(): Promise<Stats> {
  return getJson<Stats>('/api/stats')
}
