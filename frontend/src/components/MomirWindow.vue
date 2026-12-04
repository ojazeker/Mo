<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { randomCard, type CardData } from '../api'
import AvatarSection from './AvatarSection.vue'
import MoWindow from './MoWindow.vue'
import Numpad from './Numpad.vue'

/**
 * Momir Basic, migrated from js/modules/momir.js. Fetching a card prints it
 * server-side (game behaviour). Global digit/Enter/Backspace keys drive this
 * window, as in core.js — but unlike the old app, keys typed into form
 * fields (e.g. the decklist textarea) are ignored.
 */

const cmc = ref('')
const card = ref<CardData | null>(null)
const section = ref<'input' | 'card' | 'avatar'>('input')
const loading = ref(false)
const error = ref('')

function appendDigit(digit: string) {
  cmc.value += digit
}

function clear() {
  cmc.value = ''
}

async function getRandomCard() {
  if (cmc.value === '') return
  loading.value = true
  error.value = ''
  try {
    card.value = await randomCard('creature', parseInt(cmc.value, 10))
    if (!card.value.hasLocalImage || !card.value.imageUrl) {
      error.value = 'No local dithered image found for this card.'
    }
    section.value = 'card'
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    section.value = 'card'
  } finally {
    loading.value = false
  }
}

function rulesText(c: CardData): string {
  const text = (c.text || '').trim()
  if (text) return text
  const parts: string[] = []
  if (c.type) parts.push(`Type: ${c.type}`)
  if (c.power && c.toughness && c.power !== '?' && c.toughness !== '?') {
    parts.push(`P/T: ${c.power}/${c.toughness}`)
  }
  return parts.join(' | ') || 'No rules text available for this card.'
}

function goHome() {
  section.value = 'input'
  error.value = ''
  clear()
}

function onKeydown(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
  if (e.key >= '0' && e.key <= '9') appendDigit(e.key)
  if (e.key === 'Backspace' || e.key === 'Delete') clear()
  if (e.key === 'Enter') getRandomCard()
}

onMounted(() => document.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <MoWindow id="momir" title="Momir Vig" class="momir-window">
    <main class="momir-panel avatar-panel">
      <div v-if="loading" class="panel loading-state">
        <p>Loading...</p>
      </div>

      <div v-else-if="section === 'input'" class="panel input-section">
        <div class="cmc-display"><span>{{ cmc }}</span></div>
        <Numpad @digit="appendDigit" @clear="clear" @info="section = 'avatar'" />
        <button type="button" class="action-btn primary" :disabled="cmc === ''" @click="getRandomCard">
          Print Creature
        </button>
      </div>

      <div v-else-if="section === 'card'" class="panel card-section">
        <div class="card-actions">
          <button type="button" class="action-btn primary" @click="getRandomCard">Next</button>
          <button type="button" class="action-btn" @click="goHome">Back</button>
        </div>
        <div v-if="card?.hasLocalImage && card.imageUrl" class="image-frame">
          <img :src="card.imageUrl" :alt="card.name" class="card-image" />
        </div>
        <div v-if="card" class="card-rules-text">{{ rulesText(card) }}</div>
        <div v-if="error" class="error-message">{{ error }}</div>
      </div>

      <AvatarSection
        v-else
        name="momir_avatar"
        alt="Momir Vig"
        @back="section = 'input'"
      />
    </main>
  </MoWindow>
</template>
