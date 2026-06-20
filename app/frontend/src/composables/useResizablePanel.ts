import { ref, onUnmounted } from 'vue'

export interface ResizablePanelOptions {
  /** localStorage key prefix used to persist collapsed/height state */
  storageKey: string
  /** Height (px) used when expanding from a collapsed state */
  defaultHeight: number
  /** Minimum height (px); dragging below this collapses the panel */
  minHeight: number
  /** Max height as a fraction of the window height (0–1) */
  maxHeightRatio: number
}

/**
 * State + drag handlers for a bottom-docked, collapsible panel whose top edge
 * can be dragged to resize. Dragging below `minHeight` collapses the panel.
 */
export function useResizablePanel(opts: ResizablePanelOptions) {
  const { storageKey, defaultHeight, minHeight, maxHeightRatio } = opts

  const collapsed = ref(false)
  const height = ref(defaultHeight)

  function maxHeight() {
    return Math.max(minHeight, Math.floor(window.innerHeight * maxHeightRatio))
  }

  const maxHeightValue = ref(maxHeight())

  try {
    const savedCollapsed = localStorage.getItem(`${storageKey}-collapsed`)
    const savedHeight = localStorage.getItem(`${storageKey}-height`)
    if (savedCollapsed !== null) collapsed.value = savedCollapsed === '1'
    if (savedHeight !== null) {
      const h = Number(savedHeight)
      if (Number.isFinite(h) && h >= minHeight) height.value = h
    }
  } catch { /* localStorage unavailable */ }

  function persist() {
    try {
      localStorage.setItem(`${storageKey}-collapsed`, collapsed.value ? '1' : '0')
      localStorage.setItem(`${storageKey}-height`, String(Math.round(height.value)))
    } catch { /* localStorage unavailable */ }
  }

  /** Resize by a pixel delta (positive grows), clamped to [minHeight, maxHeight]. */
  function resizeBy(delta: number) {
    if (collapsed.value) return
    const next = Math.min(Math.max(height.value + delta, minHeight), maxHeightValue.value)
    if (next === height.value) return
    height.value = next
    persist()
  }

  function toggle() {
    if (collapsed.value) {
      collapsed.value = false
      if (height.value < minHeight) height.value = defaultHeight
    } else {
      collapsed.value = true
    }
    persist()
  }

  let dragging = false
  let startY = 0
  let startHeight = 0

  function onMove(e: MouseEvent) {
    if (!dragging) return
    // Panel is docked at the bottom, so dragging up (smaller clientY) grows it.
    const next = startHeight + (startY - e.clientY)
    if (next < minHeight) {
      collapsed.value = true
      stopDrag()
      return
    }
    height.value = Math.min(next, maxHeightValue.value)
  }

  function stopDrag() {
    if (!dragging) return
    dragging = false
    document.removeEventListener('mousemove', onMove)
    document.removeEventListener('mouseup', stopDrag)
    document.body.style.userSelect = ''
    document.body.style.cursor = ''
    persist()
  }

  function startDrag(e: MouseEvent) {
    if (collapsed.value) return
    dragging = true
    startY = e.clientY
    startHeight = height.value
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', stopDrag)
    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'ns-resize'
    e.preventDefault()
  }

  function onWindowResize() {
    maxHeightValue.value = maxHeight()
    if (!collapsed.value && height.value > maxHeightValue.value) {
      height.value = maxHeightValue.value
      persist()
    }
  }
  window.addEventListener('resize', onWindowResize)

  onUnmounted(() => {
    document.removeEventListener('mousemove', onMove)
    document.removeEventListener('mouseup', stopDrag)
    window.removeEventListener('resize', onWindowResize)
  })

  return { collapsed, height, startDrag, toggle, resizeBy, minHeight, maxHeight: maxHeightValue }
}
