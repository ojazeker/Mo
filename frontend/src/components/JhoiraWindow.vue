<script setup lang="ts">
import { computed, ref } from 'vue'
import { randomCardAnyCmc, type CardData } from '../api'
import AvatarSection from './AvatarSection.vue'
import MoWindow from './MoWindow.vue'

/**
 * Jhoira of the Ghitu, migrated from js/modules/jhoira.js: draws three
 * unique random instants or sorceries (preview only — nothing prints).
 * Clicking the card stack cycles which card is in front; the others keep
 * their relative order via first/second/third classes.
 */

const spellType = ref<'instant' | 'sorcery'>('instant')
const cards = ref<CardData[]>([])
const activeIndex = ref(0)
const section = ref<'input' | 'cards' | 'avatar'>('input')
const loading = ref(false)
const error = ref('')

async function draw() {
  loading.value = true
  error.value = ''
  try {
    const seen = new Set<string>()
    const successes: CardData[] = []
    let attempts = 0
    while (successes.length < 3 && attempts < 15) {
      attempts++
      try {
        const card = await randomCardAnyCmc(spellType.value, true)
        if (!seen.has(card.imageUrl)) {
          seen.add(card.imageUrl)
          successes.push(card)
        }
      } catch {
        // keep trying up to the attempt limit
      }
    }
    if (!successes.length) {
      error.value = 'No cards found.'
      return
    }
    cards.value = successes
    activeIndex.value = 0
    section.value = 'cards'
  } finally {
    loading.value = false
  }
}

function cycleActive() {
  activeIndex.value = (activeIndex.value + 1) % cards.value.length
}

// Non-active entries get first/second/third in DOM order, as in jhoira.js
const orderClasses = computed(() => {
  const classes: string[] = []
  const names = ['first', 'second', 'third']
  let orderIndex = 0
  cards.value.forEach((_, i) => {
    classes.push(i === activeIndex.value ? '' : (names[orderIndex++] ?? 'third'))
  })
  return classes
})
</script>

<template>
  <MoWindow id="jhoira" title="Jhoira of the Ghitu" class="jhoira-window">
    <main class="jhoira-panel avatar-panel">
      <div v-if="loading" class="panel loading-state">
        <p>Loading...</p>
      </div>

      <div v-else-if="section === 'input'" class="panel input-section">
        <div class="jhoira-type-toggle">
          <button
            type="button"
            class="type-toggle-btn"
            :class="{ active: spellType === 'instant' }"
            @click="spellType = 'instant'"
          >
            Instant
          </button>
          <button
            type="button"
            class="type-toggle-btn"
            :class="{ active: spellType === 'sorcery' }"
            @click="spellType = 'sorcery'"
          >
            Sorcery
          </button>
          <button type="button" class="type-toggle-btn avatar-info" @click="section = 'avatar'">?</button>
        </div>
        <button type="button" class="action-btn primary" @click="draw">Draw Spells</button>
        <div v-if="error" class="error-message">{{ error }}</div>
      </div>

      <div v-else-if="section === 'cards'" class="panel card-section">
        <div class="card-actions">
          <button type="button" class="action-btn primary" @click="draw">Next</button>
          <button type="button" class="action-btn" @click="section = 'input'">Back</button>
        </div>
        <div @click="cycleActive">
          <div
            v-for="(card, i) in cards"
            :key="card.imageUrl"
            class="jhoira-card-entry"
            :class="[{ active: i === activeIndex }, orderClasses[i]]"
          >
            <img
              v-if="card.hasLocalImage && card.imageUrl"
              class="card-image"
              :src="card.imageUrl"
              :alt="card.name || ''"
            />
            <div class="card-rules-text">{{ (card.text || '').trim() || card.type || '' }}</div>
          </div>
        </div>
      </div>

      <AvatarSection
        v-else
        name="jhoira_avatar"
        alt="Jhoira"
        @back="section = 'input'"
      />
    </main>
  </MoWindow>
</template>
