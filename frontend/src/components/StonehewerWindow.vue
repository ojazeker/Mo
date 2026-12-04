<script setup lang="ts">
import { ref } from 'vue'
import { printCard, randomCard, type CardData } from '../api'
import AvatarSection from './AvatarSection.vue'
import MoWindow from './MoWindow.vue'
import Numpad from './Numpad.vue'

/**
 * Stonehewer Giant, migrated from js/modules/stonehewer.js: draws a random
 * Equipment with CMC below the chosen maximum (≤ 13). The draw itself
 * prints server-side (no preview_only), matching the current app.
 */

const cmcStr = ref('')
const card = ref<CardData | null>(null)
const section = ref<'input' | 'card' | 'avatar'>('input')
const loading = ref(false)
const error = ref('')
const printing = ref(false)

function appendDigit(digit: string) {
  const next = cmcStr.value + digit
  if (parseInt(next, 10) > 13) return
  cmcStr.value = next
}

function clear() {
  cmcStr.value = ''
}

async function draw() {
  const max = parseInt(cmcStr.value, 10)
  if (!max || max < 1) return
  // Shuffled CMC values 0..max-1; try each until an Equipment is found
  const cmcValues = Array.from({ length: max }, (_, i) => i)
  for (let i = cmcValues.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[cmcValues[i], cmcValues[j]] = [cmcValues[j], cmcValues[i]]
  }
  loading.value = true
  error.value = ''
  try {
    let found: CardData | null = null
    for (const cmc of cmcValues) {
      try {
        found = await randomCard('artifact', cmc, { subtype: 'Equipment' })
        break
      } catch {
        // no equipment at this CMC — try the next one
      }
    }
    if (!found) {
      error.value = 'No equipment found for any CMC in that range.'
      return
    }
    card.value = found
    section.value = 'card'
  } finally {
    loading.value = false
  }
}

async function printAgain() {
  const c = card.value
  if (!c || printing.value) return
  printing.value = true
  try {
    const stem = c.imageUrl.split('/').pop() ?? ''
    await printCard('artifact', c.cmc, stem)
  } catch (e) {
    console.error('Stonehewer print failed:', e)
  } finally {
    printing.value = false
  }
}

function cardRules(c: CardData): string {
  return (c.text || '').trim() || c.type || 'No rules text.'
}
</script>

<template>
  <MoWindow id="stonehewer" title="Stonehewer Giant" class="stonehewer-window">
    <main class="stonehewer-panel avatar-panel">
      <div v-if="loading" class="panel loading-state">
        <p>Loading...</p>
      </div>

      <div v-else-if="section === 'input'" class="panel input-section">
        <div class="cmc-display"><span>{{ cmcStr ? `≤ ${cmcStr}` : '' }}</span></div>
        <Numpad @digit="appendDigit" @clear="clear" @info="section = 'avatar'" />
        <button
          type="button"
          class="action-btn primary"
          :disabled="!cmcStr || parseInt(cmcStr, 10) < 1"
          @click="draw"
        >
          Draw Equipment
        </button>
        <div v-if="error" class="error-message">{{ error }}</div>
      </div>

      <div v-else-if="section === 'card'" class="panel card-section">
        <div class="card-actions">
          <button type="button" class="action-btn primary" :disabled="printing" @click="printAgain">
            {{ printing ? 'Printing...' : 'Print' }}
          </button>
          <button type="button" class="action-btn" @click="section = 'input'">Back</button>
        </div>
        <div v-if="card?.hasLocalImage && card.imageUrl" class="image-frame">
          <img :src="card.imageUrl" :alt="card.name" class="card-image" />
        </div>
        <div v-if="card" class="card-rules-text">{{ cardRules(card) }}</div>
      </div>

      <AvatarSection
        v-else
        name="stonehewer_avatar"
        alt="Stonehewer Giant"
        @back="section = 'input'"
      />
    </main>
  </MoWindow>
</template>
