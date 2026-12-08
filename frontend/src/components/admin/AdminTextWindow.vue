<script setup lang="ts">
import { ref } from 'vue'
import { printText } from '../../adminApi'
import MoWindow from '../MoWindow.vue'

const text = ref('')
const landscape = ref(false)
const printing = ref(false)
const message = ref('')
const error = ref('')

async function print() {
  printing.value = true
  message.value = ''
  error.value = ''
  try {
    await printText(text.value, landscape.value)
    message.value = 'Text sent to printer.'
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    printing.value = false
  }
}
</script>

<template>
  <MoWindow id="admin-text" title="Text Print" class="admin-window">
    <main class="panel">
      <form class="text-form" @submit.prevent="print">
        <label for="admin-print-text">Text to print</label>
        <textarea
          id="admin-print-text"
          v-model="text"
          rows="5"
          maxlength="2000"
          placeholder="Paste an address or other plain text here..."
          :disabled="printing"
          required
        />
        <label class="landscape-option">
          <input v-model="landscape" type="checkbox" :disabled="printing" />
          Landscape / large text (90°)
        </label>
        <button type="submit" class="action-btn primary" :disabled="printing || !text.trim()">
          {{ printing ? 'Printing...' : 'Print text' }}
        </button>
      </form>
      <p v-if="message" role="status">{{ message }}</p>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    </main>
  </MoWindow>
</template>

<style scoped lang="scss">
.text-form {
  display: grid;
  gap: 0.5rem;

  .landscape-option {
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }

  textarea {
    box-sizing: border-box;
    width: 100%;
    padding: 0.4rem 0.5rem;
    border: 1px solid var(--black);
    font: inherit;
    background: var(--white);
    resize: vertical;
  }
}
</style>
