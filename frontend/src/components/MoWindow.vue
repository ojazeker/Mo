<script setup lang="ts">
import { computed } from 'vue'
import { useActiveWindow } from '../composables/activeWindow'

const props = defineProps<{
  id: string
  title: string
}>()

const active = useActiveWindow()
const isActive = computed(() => active.value === props.id)

function activate() {
  active.value = props.id
}
</script>

<template>
  <div
    class="window"
    :class="{ 'is-active-window': isActive }"
    :data-window-id="id"
    @click="activate"
    @focusin="activate"
  >
    <div class="title-bar"><span>{{ title }}</span></div>
    <slot />
  </div>
</template>
