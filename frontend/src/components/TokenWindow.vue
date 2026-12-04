<script setup lang="ts">
import { computed, ref } from 'vue'
import { fetchToken, printToken, searchTokens, type TokenDetail, type TokenSearchResult } from '../api'
import AlphaKeyboard from './AlphaKeyboard.vue'
import ColorPips from './ColorPips.vue'
import MoWindow from './MoWindow.vue'

/**
 * Token search & print, migrated from js/modules/tokens.js.
 * Same behaviour: 2-letter minimum, immediate search (no debounce),
 * detail fetch on select, keyword-aware rules text, POST /api/print/token.
 */

const query = ref('')
const results = ref<TokenSearchResult[]>([])
const selected = ref<TokenDetail | null>(null)
const error = ref('')
const printing = ref(false)

async function runSearch() {
  if (query.value.length < 2) {
    results.value = []
    return
  }
  const queryAtStart = query.value
  try {
    const found = await searchTokens(queryAtStart)
    if (query.value !== queryAtStart) return // stale response
    results.value = found
  } catch (e) {
    if (query.value !== queryAtStart) return
    console.error('Token search error:', e)
    results.value = []
  }
}

function appendLetter(letter: string) {
  query.value += letter
  runSearch()
}

function backspace() {
  if (!query.value.length) return
  query.value = query.value.slice(0, -1)
  runSearch()
}

function clearQuery() {
  query.value = ''
  results.value = []
}

async function select(token: TokenSearchResult) {
  error.value = ''
  try {
    const detail = await fetchToken(token.id)
    selected.value = detail
    if (!detail.hasLocalImage || !detail.imageUrl) {
      error.value = 'No local dithered image found for this token.'
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    selected.value = null
  }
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
    await printToken(selected.value.id)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    printing.value = false
  }
}

// Keywords line + oracle text with leading keyword lines removed (as in tokens.js)
const rulesText = computed(() => {
  const card = selected.value
  if (!card) return ''
  const keywords = card.keywords ?? []
  let oracleText = (card.oracle_text || '').trim()
  if (keywords.length) {
    oracleText = oracleText
      .split('\n')
      .filter((line) => {
        const trimmed = line.trim().toLowerCase()
        return !keywords.some((kw) => trimmed.startsWith(kw.toLowerCase()))
      })
      .join('\n')
      .trim()
  }
  const parts: string[] = []
  if (keywords.length) parts.push(keywords.join(', '))
  if (oracleText) parts.push(oracleText)
  return parts.join('\n')
})
</script>

<template>
  <MoWindow id="tokens" title="Token Print" class="token-window">
    <main class="panel token-panel">
      <div v-if="!selected">
        <div id="tokenSearchValue" class="token-search-display" :class="{ 'is-placeholder': !query }" aria-label="Search tokens">
          {{ query }}
        </div>

        <AlphaKeyboard @letter="appendLetter" @clear="clearQuery" @backspace="backspace" />

        <div class="token-results">
          <div v-if="query.length < 2" class="token-result-empty">Type 2 letters to search</div>
          <div v-else-if="!results.length" class="token-result-empty">No tokens found</div>
          <template v-else>
            <button
              v-for="token in results"
              :key="token.id"
              type="button"
              class="token-result-btn"
              @click="select(token)"
            >
              <div class="token-result-top">
                <span class="token-name">{{ token.name }}<ColorPips :colors="token.colors ?? []" /></span>
                <span v-if="token.power !== '' && token.toughness !== ''" class="token-pt">
                  {{ token.power }}/{{ token.toughness }}
                </span>
              </div>
              <div class="token-result-bottom">
                <span class="token-type-line">{{ token.type }}</span>
                <span v-if="token.keywords?.length" class="token-keywords">{{ token.keywords.join(', ') }}</span>
              </div>
            </button>
          </template>
          <div v-if="error" class="error-message">{{ error }}</div>
        </div>
      </div>

      <div v-else class="token-preview-section">
        <div class="card-actions">
          <button type="button" class="action-btn primary" :disabled="printing" @click="printSelected">
            {{ printing ? 'Printing...' : 'Print' }}
          </button>
          <button type="button" class="action-btn" @click="goHome">Back</button>
        </div>
        <div v-if="selected.hasLocalImage && selected.imageUrl" class="image-frame token-image-frame">
          <img
            class="card-image"
            :src="selected.imageUrl"
            :alt="selected.name"
            @load="scrollToWindow"
            @error="scrollToWindow"
          />
        </div>
        <div v-if="rulesText" class="card-rules-text">{{ rulesText }}</div>
        <div v-if="error" class="error-message">{{ error }}</div>
      </div>
    </main>
  </MoWindow>
</template>
