<script setup lang="ts">
import { ref } from 'vue'
import { provideActiveWindow } from './composables/activeWindow'
import AdminView from './components/admin/AdminView.vue'
import CardSearchWindow from './components/CardSearchWindow.vue'
import DecklistWindow from './components/DecklistWindow.vue'
import JhoiraWindow from './components/JhoiraWindow.vue'
import MomirWindow from './components/MomirWindow.vue'
import StonehewerWindow from './components/StonehewerWindow.vue'
import TokenWindow from './components/TokenWindow.vue'
import Top8Window from './components/Top8Window.vue'
import WindowRow from './components/WindowRow.vue'

// Same layout as the current app's index.html.
provideActiveWindow('momir')

// Mo Admin lives at .../admin (e.g. /v2/admin); no router needed for two views.
const showAdmin = window.location.pathname.replace(/\/+$/, '').endsWith('/admin')

const decklist = ref<InstanceType<typeof DecklistWindow> | null>(null)
</script>

<template>
  <AdminView v-if="showAdmin" />
  <div v-else class="container">
    <WindowRow class="avatar-windows">
      <MomirWindow />
      <StonehewerWindow />
      <JhoiraWindow />
    </WindowRow>

    <TokenWindow />

    <CardSearchWindow />

    <WindowRow class="deck-row">
      <DecklistWindow ref="decklist" />
      <Top8Window @deck-loaded="(text) => decklist?.loadDeck(text)" />
    </WindowRow>
  </div>
</template>
