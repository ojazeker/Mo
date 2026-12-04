<script setup lang="ts">
/** On-screen A–Z keyboard with Del / Space / Backspace, as in the current app. */
defineEmits<{
  letter: [letter: string]
  clear: []
  backspace: []
}>()

const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
</script>

<template>
  <div class="alpha-keyboard">
    <button
      v-for="letter in LETTERS"
      :key="letter"
      type="button"
      class="keyboard-key"
      @click="$emit('letter', letter)"
    >
      {{ letter }}
    </button>
    <button type="button" class="keyboard-key keyboard-clear" @click="$emit('clear')">Del</button>
    <button type="button" class="keyboard-key keyboard-space" @click="$emit('letter', ' ')">Space</button>
    <button type="button" class="keyboard-key keyboard-backspace" @click="$emit('backspace')">&larr;</button>
  </div>
</template>
