<script setup lang="ts">
/** W/U/B/R/G colour pips, ordered as in ui-helpers.js. */
const props = defineProps<{ colors: string[] }>()

const ORDER = ['W', 'U', 'B', 'R', 'G'] as const

function ordered(): string[] {
  const found = new Set(props.colors.map((c) => c.toUpperCase()))
  return ORDER.filter((c) => found.has(c))
}
</script>

<template>
  <span v-if="ordered().length" class="token-pips">
    <span
      v-for="color in ordered()"
      :key="color"
      class="token-pip"
      :class="`token-pip-${color.toLowerCase()}`"
      :title="color"
    />
  </span>
</template>
