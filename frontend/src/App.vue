<script setup lang="ts">
import LibraryStats from './components/LibraryStats.vue'
</script>

<template>
  <header class="app-header">
    <h1>Mo</h1>
    <p class="tagline">v2 preview — the current app remains at <a href="/">/</a></p>
  </header>
  <main>
    <LibraryStats />
  </main>
</template>

<style scoped lang="scss">
.app-header {
  padding: 1rem;
  border-bottom: 2px solid #000;

  h1 {
    margin: 0;
    font-size: 1.5rem;
  }

  .tagline {
    margin: 0.25rem 0 0;
    font-size: 0.85rem;
    color: #555;
  }
}

main {
  padding: 1rem;
}
</style>
