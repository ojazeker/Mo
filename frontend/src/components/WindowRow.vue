<script setup lang="ts">
import { ref } from 'vue'
import { useActiveWindow } from '../composables/activeWindow'

/**
 * Horizontally scroll-snapping row of windows. After a snap, the window
 * nearest the scroll position becomes the active one (same behaviour as
 * the current app's scrollend handler).
 */
const rowEl = ref<HTMLElement | null>(null)
const active = useActiveWindow()

function onScrollEnd() {
  const row = rowEl.value
  if (!row) return
  const windows = Array.from(row.querySelectorAll<HTMLElement>('.window'))
  if (!windows.length) return
  const snapped = windows.reduce((closest, el) =>
    Math.abs(el.offsetLeft - row.scrollLeft) < Math.abs(closest.offsetLeft - row.scrollLeft)
      ? el
      : closest,
  )
  const id = snapped.dataset.windowId
  if (id) active.value = id
}
</script>

<template>
  <div ref="rowEl" class="window-row" @scrollend="onScrollEnd">
    <slot />
  </div>
</template>
