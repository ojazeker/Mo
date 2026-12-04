<script setup lang="ts">
import { ref } from 'vue'
import { printAvatar } from '../api'

/** Avatar info panel: dithered avatar image with Print/Back. */
const props = defineProps<{
  name: string
  alt: string
}>()

defineEmits<{ back: [] }>()

const printing = ref(false)

async function doPrint() {
  if (printing.value) return
  printing.value = true
  try {
    await printAvatar(props.name)
  } catch (e) {
    console.error('Avatar print failed:', e)
  } finally {
    printing.value = false
  }
}
</script>

<template>
  <div class="panel card-section">
    <div class="card-actions">
      <button type="button" class="action-btn primary" :disabled="printing" @click="doPrint">
        {{ printing ? 'Printing...' : 'Print' }}
      </button>
      <button type="button" class="action-btn" @click="$emit('back')">Back</button>
    </div>
    <div class="image-frame">
      <img :src="`/api/avatar-image?name=${encodeURIComponent(name)}`" :alt="alt" class="card-image" />
    </div>
  </div>
</template>
