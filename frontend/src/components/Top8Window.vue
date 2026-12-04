<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchTop8Deck, fetchTop8Index, type Top8Index } from '../api'
import MoWindow from './MoWindow.vue'

/**
 * Saved MTGTOP8 decklists, migrated from js/modules/top8.js.
 * Selecting a deck hands its text to the Deck Print window.
 */

const emit = defineEmits<{
  deckLoaded: [text: string]
}>()

const FORMATS = [
  { value: 'premodern', label: 'Premodern' },
  { value: 'modern', label: 'Modern' },
  { value: 'pauper', label: 'Pauper' },
  { value: 'standard', label: 'Standard' },
]

const format = ref('premodern')
const index = ref<Top8Index | null>(null)
const error = ref('')
const activeDeck = ref('')

onMounted(async () => {
  try {
    index.value = await fetchTop8Index()
  } catch (e) {
    console.error('Top8 index load failed:', e)
    error.value = 'Could not load deck index. Run the build script first.'
  }
})

function decks() {
  return index.value?.[format.value] ?? []
}

async function loadDeck(file: string, name: string) {
  error.value = ''
  activeDeck.value = name
  try {
    const text = await fetchTop8Deck(format.value, file)
    emit('deckLoaded', text)
  } catch (e) {
    error.value = `Could not load deck: ${e instanceof Error ? e.message : e}`
  }
}
</script>

<template>
  <MoWindow id="top8" title="Top 8 Decks" class="top8-window">
    <div class="panel top8-panel">
      <div class="top8-controls">
        <select v-model="format" class="top8-select" @change="activeDeck = ''">
          <option v-for="f in FORMATS" :key="f.value" :value="f.value">{{ f.label }}</option>
        </select>
      </div>

      <div class="top8-deck-list">
        <p v-if="!index && !error" class="top8-empty">Loading decks&hellip;</p>
        <p v-else-if="index && !decks().length" class="top8-empty">No decks found for this format.</p>
        <button
          v-for="deck in decks()"
          :key="deck.file"
          type="button"
          class="top8-deck-btn"
          :class="{ active: deck.name === activeDeck }"
          @click="loadDeck(deck.file, deck.name)"
        >
          {{ deck.name }}
        </button>
      </div>

      <div v-if="error" class="error-message">{{ error }}</div>
    </div>
  </MoWindow>
</template>
