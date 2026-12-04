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

export interface DecklistLookupResult {
  name: string
  found: boolean
  imageUrl: string
  card_type: string
  cmc: number
  filename: string
  text: string
  type: string
}

export type Top8Index = Record<string, { name: string; file: string }[]>

/** Response of /api/card/... (random card endpoints). */
export interface CardData {
  name: string
  type: string
  manaCost: string
  manaValue: number
  text: string
  power: string
  toughness: string
  setCode: string
  card_type: string
  cmc: number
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

export async function decklistLookup(names: string[]): Promise<DecklistLookupResult[]> {
  const res = await fetch('/api/decklist/lookup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ names }),
  })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  const data = (await res.json()) as { results?: DecklistLookupResult[] }
  return data.results ?? []
}

export interface DecklistPrintEntry {
  card_type: string
  cmc: number
  filename: string
  quantity: number
}

export async function printDecklist(cards: DecklistPrintEntry[]): Promise<void> {
  const res = await fetch('/api/decklist/print', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ cards }),
  })
  const data = (await res.json()) as { success?: boolean; error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Print failed')
  }
}

export function fetchTop8Index(): Promise<Top8Index> {
  return getJson<Top8Index>('/api/top8/index')
}

export async function fetchTop8Deck(format: string, file: string): Promise<string> {
  const res = await fetch(`/api/top8/${encodeURIComponent(format)}/${encodeURIComponent(file)}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.text()
}

/**
 * Random card at a given CMC. Note: unless previewOnly is set the server
 * prints the card as a side effect (Momir/Stonehewer game behaviour).
 */
export async function randomCard(
  cardType: string,
  cmc: number,
  opts: { subtype?: string; previewOnly?: boolean } = {},
): Promise<CardData> {
  const params = new URLSearchParams()
  if (opts.subtype) params.set('subtype', opts.subtype)
  if (opts.previewOnly) params.set('preview_only', 'true')
  const qs = params.toString()
  const res = await fetch(`/api/card/${cardType}/${cmc}${qs ? `?${qs}` : ''}`)
  const data = (await res.json()) as CardData & { error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Card not found')
  }
  return data
}

/** Random card of a type across all CMCs (never prints server-side here). */
export async function randomCardAnyCmc(cardType: string, previewOnly: boolean): Promise<CardData> {
  const qs = previewOnly ? '?preview_only=true' : ''
  const res = await fetch(`/api/card/random/${cardType}${qs}`)
  const data = (await res.json()) as CardData & { error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Card not found')
  }
  return data
}

export async function printAvatar(name: string): Promise<void> {
  const res = await fetch(`/api/print/avatar?name=${encodeURIComponent(name)}`, { method: 'POST' })
  const data = (await res.json()) as { success?: boolean; error?: string }
  if (!res.ok || !data.success) {
    throw new Error(data.error ?? 'Print failed')
  }
}
