import { defineStore } from 'pinia'
import { ref } from 'vue'

// Minimal View Transitions API surface (not in older TS DOM lib versions)
interface ViewTransition {
  ready: Promise<void>
  finished: Promise<void>
}
type DocumentWithViewTransition = Document & {
  startViewTransition(callback: () => void): ViewTransition
}

const THEME_KEY = 'dg-theme'

/**
 * Dark/light theme state with an animated toggle: uses the View Transitions API
 * (Chrome / Edge / Safari 18+) for a circular reveal expanding from the toggle
 * button, falling back to a CSS clip-path ripple div on unsupported browsers.
 * Persisted to localStorage; initialized on first use so there is no flash.
 */
export const useThemeStore = defineStore('theme', () => {
  const isDark = ref(true)
  const isTransitioning = ref(false)

  function applyTheme() {
    document.documentElement.classList.toggle('dark', isDark.value)
    document.documentElement.classList.toggle('light', !isDark.value)
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY)
    isDark.value = saved ? saved === 'dark' : true
    applyTheme()
  }

  async function toggleTheme(e: MouseEvent) {
    if (isTransitioning.value) return
    isTransitioning.value = true

    const btn = e.currentTarget as HTMLElement
    const rect = btn.getBoundingClientRect()
    const ox = Math.round(rect.left + rect.width / 2)
    const oy = Math.round(rect.top + rect.height / 2)
    const maxR = Math.ceil(Math.hypot(
      Math.max(ox, window.innerWidth - ox),
      Math.max(oy, window.innerHeight - oy)
    ))

    const newDark = !isDark.value
    // Final background color after ripple expansion (new theme base)
    const rippleBg = newDark ? '#09090f' : '#f2f0f8'

    // ── View Transitions API (Chrome / Edge / Safari 18+) ──
    if ('startViewTransition' in document) {
      const t = (document as DocumentWithViewTransition).startViewTransition(() => {
        isDark.value = newDark
        localStorage.setItem(THEME_KEY, newDark ? 'dark' : 'light')
        applyTheme()
      })
      await t.ready
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${ox}px ${oy}px)`, `circle(${maxR}px at ${ox}px ${oy}px)`] },
        { duration: 850, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', pseudoElement: '::view-transition-new(root)' }
      )
      await t.finished
      isTransitioning.value = false
      return
    }

    // ── Fallback: CSS clip-path ripple div ──
    const body = window.document.body
    // 1. Create ripple div (new theme color), expand from button
    const ripple = window.document.createElement('div')
    Object.assign(ripple.style, {
      position: 'fixed', inset: '0', zIndex: '99999',
      pointerEvents: 'none',
      background: rippleBg,
      clipPath: `circle(0px at ${ox}px ${oy}px)`,
      transition: 'clip-path 0.85s cubic-bezier(0.22, 1, 0.36, 1)',
      willChange: 'clip-path',
    })
    body.appendChild(ripple)

    // 2. Trigger expansion on next frame
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        ripple.style.clipPath = `circle(${maxR}px at ${ox}px ${oy}px)`
      })
    })

    // 3. Switch theme at ~85% ripple coverage (ripple hides the flash)
    await new Promise(r => setTimeout(r, 680))
    isDark.value = newDark
    localStorage.setItem(THEME_KEY, newDark ? 'dark' : 'light')
    applyTheme()

    // 4. Remove div after animation ends
    await new Promise(r => setTimeout(r, 200))
    body.removeChild(ripple)
    isTransitioning.value = false
  }

  initTheme()

  return { isDark, toggleTheme }
})
