/** Thin typed wrapper around the existing Flask API. */

export interface Stats {
  total_cards: number
  total_creatures: number
  cards_by_type: Record<string, number>
  creatures_by_cmc: Record<string, number>
  total_tokens: number
  has_token_images: boolean
}

export interface CardSearchResult {
  name: string
  type: string
  card_type: string
  cmc: number
  power: string
  toughness: string
  text: string
  manaCost: string
  filename: string
  imageUrl: string
}

export interface TokenSearchResult {
  id: string
  name: string
  type: string
  colors: string[]
  power: string
  toughness: string
  keywords: string[]
}

export interface TokenDetail {
  id: string
  name: string
  type: string
  power: string
  toughness: string
  colors: string[]
  keywords: string[]
  oracle_text: string
  success: boolean
  hasLocalImage: boolean
  imageUrl: string
}

/** Colours present in a mana cost string, e.g. "{1}{W}{U}" -> ["W", "U"]. */
export function colorsFromManaCost(manaCost: string): string[] {
  return manaCost.toUpperCase().match(/[WUBRG]/g) ?? []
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

export async function searchCards(query: string): Promise<CardSearchResult[]> {
  const data = await getJson<{ results: CardSearchResult[] }>(
    `/api/cards/search?q=${encodeURIComponent(query)}`,
  )
  return data.results ?? []
}

export function cardImageUrl(cardType: string, cmc: number, filename: string): string {
  return `/api/image/${cardType}/${cmc}/${encodeURIComponent(filename)}`
}

/** Fire a print job for a card; throws with the server's message on failure. */
export async function printCard(cardType: string, cmc: number, filename: string): Promise<void> {
  const res = await fetch(
    `/api/print/card/${cardType}/${cmc}/${encodeURIComponent(filename)}`,
    { method: 'POST' },
  )
  const data = (await res.json()) as { success?: boolean; error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Print failed')
  }
}

export async function searchTokens(query: string): Promise<TokenSearchResult[]> {
  const data = await getJson<{ results: TokenSearchResult[] }>(
    `/api/tokens/search?q=${encodeURIComponent(query)}`,
  )
  return data.results ?? []
}

export async function fetchToken(tokenId: string): Promise<TokenDetail> {
  const res = await fetch(`/api/token/${encodeURIComponent(tokenId)}`)
  const data = (await res.json()) as TokenDetail & { error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Token not found')
  }
  return data
}

/** Fire a print job for a token; throws with the server's message on failure. */
export async function printToken(tokenId: string): Promise<void> {
  const res = await fetch(`/api/print/token/${encodeURIComponent(tokenId)}`, { method: 'POST' })
  const data = (await res.json()) as { success?: boolean; error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Print failed')
  }
}
