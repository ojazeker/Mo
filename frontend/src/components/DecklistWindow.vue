<script setup lang="ts">
import { ref } from 'vue'
import { decklistLookup, printDecklist, type DecklistLookupResult } from '../api'
import MoWindow from './MoWindow.vue'

/**
 * Decklist entry, preview and multi-card printing, migrated from
 * js/modules/decklist.js. Print order follows the list order (the server
 * prints sequentially in one thread — do not reorder).
 */

interface DeckEntry extends Partial<DecklistLookupResult> {
  quantity: number
  name: string
  section: 'deck' | 'sideboard'
}

const PLACEHOLDER = `Paste decklist here...

Deck
4 Counterspell
4 Opt
17 Island

Sideboard
3 Annul`

const text = ref('')
const cards = ref<DeckEntry[]>([])
const previewing = ref(false)
const loading = ref(false)
const inputError = ref('')
const printing = ref(false)

function parseDecklistText(raw: string): DeckEntry[] {
  const entries: DeckEntry[] = []
  let section: DeckEntry['section'] = 'deck'
  for (const rawLine of raw.split('\n')) {
    const line = rawLine.trim()
    if (!line) continue
    const lower = line.toLowerCase()
    if (lower === 'deck' || lower === 'maindeck' || lower === 'main deck') { section = 'deck'; continue }
    if (lower === 'sideboard' || lower === 'side' || lower === 'sb') { section = 'sideboard'; continue }
    const match = line.match(/^(\d+)x?\s+(.+)$/)
    if (match) {
      entries.push({ quantity: parseInt(match[1], 10), name: match[2].trim(), section })
    }
  }
  return entries
}

async function preview() {
  inputError.value = ''
  const entries = parseDecklistText(text.value.trim())
  if (!entries.length) {
    inputError.value = 'No cards found. Paste a list like "4 Counterspell".'
    return
  }
  loading.value = true
  try {
    const results = await decklistLookup(entries.map((e) => e.name))
    cards.value = entries.map((entry, i) => ({ ...entry, ...(results[i] ?? {}) }))
    previewing.value = true
    scrollToSelf()
  } catch (e) {
    console.error('Decklist lookup failed:', e)
    inputError.value = 'Lookup failed. Is the server running?'
  } finally {
    loading.value = false
  }
}

function scrollToSelf() {
  const win = document.querySelector('.decklist-window')
  if (!win) return
  const top = win.getBoundingClientRect().top + window.scrollY - 8
  window.scrollTo({ top, behavior: 'smooth' })
}

function remove(index: number) {
  cards.value.splice(index, 1)
}

function goBack() {
  previewing.value = false
  inputError.value = ''
}

async function printAll() {
  const printable = cards.value.filter((c) => c.found && c.card_type)
  if (!printable.length || printing.value) return
  printing.value = true
  try {
    await printDecklist(
      printable.map((c) => ({
        card_type: c.card_type!,
        cmc: c.cmc ?? 0,
        filename: c.filename ?? '',
        quantity: c.quantity,
      })),
    )
  } catch (e) {
    console.error('Decklist print failed:', e)
  } finally {
    printing.value = false
  }
}

function foundCount(): number {
  return cards.value.filter((c) => c.found).length
}

function sectionLabelBefore(index: number): string | null {
  const card = cards.value[index]
  const prev = cards.value[index - 1]
  if (!prev || prev.section !== card.section) {
    return card.section === 'sideboard' ? 'Sideboard' : 'Deck'
  }
  return null
}

/** Used by the Top 8 window: load a decklist and preview it immediately. */
async function loadDeck(deckText: string) {
  text.value = deckText
  previewing.value = false
  inputError.value = ''
  document
    .querySelector('.decklist-window')
    ?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'start' })
  await new Promise((r) => setTimeout(r, 120)) // let the scroll settle
  await preview()
}

defineExpose({ loadDeck })
</script>

<template>
  <MoWindow id="decklist" title="Deck Print" class="decklist-window">
    <main class="panel decklist-panel">
      <div v-if="loading" class="panel loading-state">
        <p>Loading...</p>
      </div>

      <div v-else-if="!previewing">
        <textarea v-model="text" class="decklist-textarea" :placeholder="PLACEHOLDER" />
        <button type="button" class="action-btn primary" @click="preview">Preview</button>
        <div v-if="inputError" class="error-message">{{ inputError }}</div>
      </div>

      <div v-else>
        <div class="card-actions">
          <button type="button" class="action-btn primary" :disabled="printing" @click="printAll">
            {{ printing ? 'Printing...' : 'Print All' }}
          </button>
          <button type="button" class="action-btn" @click="goBack">Back</button>
        </div>
        <div class="decklist-status">{{ foundCount() }} of {{ cards.length }} cards found locally.</div>
        <div class="decklist-cards">
          <template v-for="(card, index) in cards" :key="`${card.name}-${index}`">
            <div v-if="sectionLabelBefore(index)" class="decklist-section-label">
              {{ sectionLabelBefore(index) }}
            </div>
            <div class="decklist-card-entry" :class="{ 'not-found': !card.found }">
              <button type="button" class="decklist-card-remove" @click="remove(index)">&times;</button>
              <img v-if="card.found && card.imageUrl" :src="card.imageUrl" :alt="card.name" />
              <div v-else class="decklist-card-not-found">{{ card.name }} (not found)</div>
              <div class="decklist-card-label">{{ card.quantity }}x - {{ card.name }}</div>
            </div>
          </template>
        </div>
      </div>
    </main>
  </MoWindow>
</template>
