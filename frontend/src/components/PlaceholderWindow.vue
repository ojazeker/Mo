<script setup lang="ts">
import MoWindow from './MoWindow.vue'

/** Stand-in for a feature that hasn't been migrated to v2 yet. */
defineProps<{
  id: string
  title: string
}>()
</script>

<template>
  <MoWindow :id="id" :title="title">
    <main class="panel">
      <p class="placeholder-note">
        Not migrated to v2 yet — use the <a href="/">current app</a>.
      </p>
    </main>
  </MoWindow>
</template>

<style scoped>
.placeholder-note {
  margin: 0;
  padding: 1rem 0;
  text-align: center;
  color: var(--gray4);
}
</style>
