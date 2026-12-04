<script setup lang="ts">
import { computed } from 'vue'

/** W/U/B/R/G colour pips derived from a mana cost string, as in ui-helpers.js. */
const props = defineProps<{ manaCost: string }>()

const ORDER = ['W', 'U', 'B', 'R', 'G'] as const

const colors = computed(() => {
  const found = new Set(props.manaCost.toUpperCase().match(/[WUBRG]/g) ?? [])
  return ORDER.filter((c) => found.has(c))
})
</script>

<template>
  <span v-if="colors.length" class="token-pips">
    <span
      v-for="color in colors"
      :key="color"
      class="token-pip"
      :class="`token-pip-${color.toLowerCase()}`"
      :title="color"
    />
  </span>
</template>
