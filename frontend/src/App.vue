<script setup lang="ts">
import { ref } from 'vue'
import { provideActiveWindow } from './composables/activeWindow'
import CardSearchWindow from './components/CardSearchWindow.vue'
import DecklistWindow from './components/DecklistWindow.vue'
import PlaceholderWindow from './components/PlaceholderWindow.vue'
import TokenWindow from './components/TokenWindow.vue'
import Top8Window from './components/Top8Window.vue'
import WindowRow from './components/WindowRow.vue'

// Same layout as the current app's index.html; windows are migrated one by
// one (Phase 2) — unmigrated features show a placeholder pointing to /.
provideActiveWindow('momir')

const decklist = ref<InstanceType<typeof DecklistWindow> | null>(null)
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
      <DecklistWindow ref="decklist" />
      <Top8Window @deck-loaded="(text) => decklist?.loadDeck(text)" />
    </WindowRow>
  </div>
</template>
