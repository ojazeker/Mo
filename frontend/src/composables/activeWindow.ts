import { inject, provide, ref, type InjectionKey, type Ref } from 'vue'

/**
 * Active-window tracking, mirroring the current app's behaviour
 * (js/modules/core.js): the last clicked/focused/snapped-to window gets
 * the `is-active-window` chrome.
 */
const ACTIVE_WINDOW: InjectionKey<Ref<string>> = Symbol('active-window')

export function provideActiveWindow(initialId: string): Ref<string> {
  const active = ref(initialId)
  provide(ACTIVE_WINDOW, active)
  return active
}

export function useActiveWindow(): Ref<string> {
  const active = inject(ACTIVE_WINDOW)
  if (!active) throw new Error('useActiveWindow() called outside provider')
  return active
}
