<script setup lang="ts">
import { provideActiveWindow } from './composables/activeWindow'
import CardSearchWindow from './components/CardSearchWindow.vue'
import TokenWindow from './components/TokenWindow.vue'
import PlaceholderWindow from './components/PlaceholderWindow.vue'
import WindowRow from './components/WindowRow.vue'

// Same layout as the current app's index.html; windows are migrated one by
// one (Phase 2) — unmigrated features show a placeholder pointing to /.
provideActiveWindow('momir')
</script>

<template>
  <div class="container">
    <WindowRow class="avatar-windows">
      <PlaceholderWindow id="momir" title="Momir Vig" />
      <PlaceholderWindow id="stonehewer" title="Stonehewer Giant" />
      <PlaceholderWindow id="jhoira" title="Jhoira of the Ghitu" />
    </WindowRow>

    <TokenWindow />

    <CardSearchWindow />

    <WindowRow class="deck-row">
      <PlaceholderWindow id="decklist" title="Deck Print" />
      <PlaceholderWindow id="top8" title="Top 8 Decks" />
    </WindowRow>
  </div>
</template>
