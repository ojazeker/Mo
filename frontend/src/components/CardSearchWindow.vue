<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { cardImageUrl, colorsFromManaCost, printCard, searchCards, type CardSearchResult } from '../api'
import AlphaKeyboard from './AlphaKeyboard.vue'
import ColorPips from './ColorPips.vue'
import MoWindow from './MoWindow.vue'

/**
 * Card search & print, migrated from js/modules/card-search.js.
 * Same behaviour: on-screen keyboard, 3-letter minimum, 300 ms debounce,
 * preview with rules text, print via POST /api/print/card/...
 */

const query = ref('')
const results = ref<CardSearchResult[]>([])
const searching = ref(false)
const selected = ref<CardSearchResult | null>(null)
const error = ref('')
const printing = ref(false)

let debounceTimer: ReturnType<typeof setTimeout> | undefined

function scheduleSearch() {
  clearTimeout(debounceTimer)
  if (query.value.length < 3) {
    searching.value = false
    results.value = []
    return
  }
  searching.value = true
  debounceTimer = setTimeout(runSearch, 300)
}

async function runSearch() {
  const queryAtStart = query.value
  try {
    const found = await searchCards(queryAtStart)
    if (query.value !== queryAtStart) return // stale response
    results.value = found
  } catch (e) {
    if (query.value !== queryAtStart) return
    console.error('Card search error:', e)
    results.value = []
  } finally {
    if (query.value === queryAtStart) searching.value = false
  }
}

function appendLetter(letter: string) {
  query.value += letter
  scheduleSearch()
}

function backspace() {
  if (!query.value.length) return
  query.value = query.value.slice(0, -1)
  scheduleSearch()
}

function clearQuery() {
  query.value = ''
  scheduleSearch()
}

function select(card: CardSearchResult) {
  error.value = ''
  selected.value = card
}

function goHome() {
  selected.value = null
  error.value = ''
}

function scrollToWindow(event: Event) {
  const windowEl = (event.target as HTMLElement).closest('.window')
  if (!windowEl) return
  const top = windowEl.getBoundingClientRect().top + window.scrollY - 8
  window.scrollTo({ top, behavior: 'smooth' })
}

async function printSelected() {
  if (!selected.value || printing.value) return
  printing.value = true
  error.value = ''
  try {
    await printCard(selected.value.card_type || 'creature', selected.value.cmc, selected.value.filename)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    printing.value = false
  }
}

function showPT(card: CardSearchResult): boolean {
  return (
    card.card_type === 'creature' &&
    card.power !== '' && card.toughness !== '' &&
    card.power !== '?' && card.toughness !== '?'
  )
}

onBeforeUnmount(() => clearTimeout(debounceTimer))
</script>

<template>
  <MoWindow id="card-search" title="Card Print" class="card-search-window">
    <main class="panel card-search-panel">
      <div v-if="!selected">
        <div id="cardSearchValue" class="token-search-display" :class="{ 'is-placeholder': !query }" aria-label="Search cards">
          {{ query }}
        </div>

        <AlphaKeyboard @letter="appendLetter" @clear="clearQuery" @backspace="backspace" />

        <div class="token-results">
          <div v-if="query.length < 3" class="token-result-empty">Type 3 letters to search</div>
          <div v-else-if="searching" class="token-result-empty">Searching...</div>
          <div v-else-if="!results.length" class="token-result-empty">No cards found</div>
          <template v-else>
            <button
              v-for="card in results"
              :key="`${card.card_type}-${card.cmc}-${card.filename}`"
              type="button"
              class="token-result-btn"
              @click="select(card)"
            >
              <div class="token-result-top">
                <span class="token-name">{{ card.name }}<ColorPips :colors="colorsFromManaCost(card.manaCost || '')" /></span>
                <span v-if="showPT(card)" class="token-pt">{{ card.power }}/{{ card.toughness }}</span>
              </div>
              <div class="token-result-top">
                <span class="token-type-line">{{ card.type }}</span>
                <span class="token-pt">CMC {{ card.cmc }}</span>
              </div>
            </button>
          </template>
        </div>
      </div>

      <div v-else class="token-preview-section">
        <div class="card-actions">
          <button type="button" class="action-btn primary" :disabled="printing" @click="printSelected">
            {{ printing ? 'Printing...' : 'Print' }}
          </button>
          <button type="button" class="action-btn" @click="goHome">Back</button>
        </div>
        <div class="image-frame token-image-frame">
          <img
            class="card-image"
            :src="cardImageUrl(selected.card_type || 'creature', selected.cmc, selected.filename)"
            :alt="selected.name"
            @load="scrollToWindow"
            @error="scrollToWindow"
          />
        </div>
        <div class="card-rules-text">{{ (selected.text || '').trim() }}</div>
        <div v-if="error" class="error-message">{{ error }}</div>
      </div>
    </main>
  </MoWindow>
</template>
