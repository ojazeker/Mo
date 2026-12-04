<script setup lang="ts">
/** CMC numpad with avatar-info (?) and clear keys, as in the current app. */
defineEmits<{
  digit: [digit: string]
  clear: []
  info: []
}>()

const DIGIT_ROWS = ['7', '8', '9', '4', '5', '6', '1', '2', '3']
</script>

<template>
  <div class="numpad">
    <button
      v-for="d in DIGIT_ROWS"
      :key="d"
      type="button"
      class="numpad-btn"
      @click="$emit('digit', d)"
    >
      {{ d }}
    </button>
    <button type="button" class="numpad-btn avatar-info" @click="$emit('info')">?</button>
    <button type="button" class="numpad-btn" @click="$emit('digit', '0')">0</button>
    <button type="button" class="numpad-btn" @click="$emit('clear')">clear</button>
  </div>
</template>
