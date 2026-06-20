<script setup lang="ts">
import { ref, watch, nextTick, onMounted, onUnmounted } from 'vue'

export interface Fixation {
  x: number
  y: number
}

const props = defineProps<{
  imageSrc: string       // base64 or URL
  saliencySrc?: string   // base64 overlay result
  width: number          // Current display image size (original or saliency), for canvas sizing
  height: number
  nativeWidth: number    // Original image size (fixation coordinate space, never changes)
  nativeHeight: number
  modelName: string
  fixations: Fixation[]
  fitView?: boolean      // Scale image to fit the visible area instead of filling width + scrolling
}>()

const emit = defineEmits<{
  'update:fixations': [fixations: Fixation[]]
}>()

const canvasEl = ref<HTMLCanvasElement | null>(null)
const containerEl = ref<HTMLDivElement | null>(null)
const stageEl = ref<HTMLDivElement | null>(null)

// Scale ratio (canvas display size / actual image size)
const scale = ref(1)

// Drag state
const dragging = ref<number | null>(null)  // index of fixation being dragged
const dragOffset = ref({ x: 0, y: 0 })

// Image cache: avoid new Image() on every draw() → flicker from async load after clearRect.
// Small LRU keeps the current image hot (smooth dragging) while capping memory: only the
// current original/saliency/raw plus a few recent switches need to stay resident.
const IMG_CACHE_MAX = 8
const imgCache = new Map<string, HTMLImageElement>()

function cacheGet(src: string): HTMLImageElement | undefined {
  const img = imgCache.get(src)
  if (img) {
    imgCache.delete(src)
    imgCache.set(src, img)  // re-insert to mark as most-recently-used
  }
  return img
}

function cacheSet(src: string, img: HTMLImageElement) {
  imgCache.set(src, img)
  if (imgCache.size > IMG_CACHE_MAX) {
    const oldest = imgCache.keys().next().value
    if (oldest !== undefined) imgCache.delete(oldest)
  }
}

// rAF throttle: emit at most 60fps while dragging
let dragRafId: number | null = null

// ── Coordinate conversion ──────────────────────────────────────────────
// Fixation coordinates always live in original image space (nativeWidth x nativeHeight)
// Map proportionally whether showing original or differently sized saliency image

function canvasToImage(cx: number, cy: number): Fixation {
  const rect = canvasEl.value!.getBoundingClientRect()
  return {
    x: Math.round((cx - rect.left) / rect.width * props.nativeWidth),
    y: Math.round((cy - rect.top) / rect.height * props.nativeHeight),
  }
}

function imageToCanvas(ix: number, iy: number): { x: number; y: number } {
  const canvas = canvasEl.value!
  return {
    x: ix / props.nativeWidth * canvas.width,
    y: iy / props.nativeHeight * canvas.height,
  }
}

// ── Compute scale ratio ──────────────────────────────────────────
// The canvas backing buffer is sized to the on-screen display size so drawImage
// renders the source image at display resolution. In fill-width mode that is the
// container width; in fit-to-view mode the image is bounded by BOTH the available
// width and height (aspect preserved), so a tall image is not given an oversized
// buffer that CSS then has to resample.
function computeScale() {
  if (!containerEl.value || !props.width || !props.height) return
  const maxW = containerEl.value.clientWidth

  if (props.fitView) {
    const maxH = (stageEl.value ?? containerEl.value).clientHeight
    const fit = maxH > 0
      ? Math.min(maxW / props.width, maxH / props.height, 1)
      : Math.min(maxW / props.width, 1)
    scale.value = fit > 0 ? fit : 1
  } else {
    scale.value = Math.min(maxW / props.width, 1)
  }

  if (canvasEl.value) {
    canvasEl.value.width = props.width * scale.value
    canvasEl.value.height = props.height * scale.value
  }
}

// ── Draw ──────────────────────────────────────────────────
function renderFrame(ctx: CanvasRenderingContext2D, canvas: HTMLCanvasElement, img: HTMLImageElement) {
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height)

  if (props.modelName !== 'III') return
  const pts = props.fixations
  if (pts.length === 0) return

  // Connect lines (gradient)
  if (pts.length > 1) {
    for (let i = 0; i < pts.length - 1; i++) {
      const a = imageToCanvas(pts[i].x, pts[i].y)
      const b = imageToCanvas(pts[i + 1].x, pts[i + 1].y)
      const grad = ctx.createLinearGradient(a.x, a.y, b.x, b.y)
      const t = i / (pts.length - 1)
      grad.addColorStop(0, `rgba(167,139,250,${0.4 + t * 0.4})`)
      grad.addColorStop(1, `rgba(167,139,250,${0.4 + (i+1) / (pts.length - 1) * 0.4})`)
      ctx.beginPath()
      ctx.strokeStyle = grad
      ctx.lineWidth = 1.5
      ctx.moveTo(a.x, a.y)
      ctx.lineTo(b.x, b.y)
      ctx.stroke()
    }
  }

  // Nodes
  pts.forEach((pt, i) => {
    const { x, y } = imageToCanvas(pt.x, pt.y)
    const isLast = i === pts.length - 1
    const r = isLast ? 10 : 7

    // Outer glow
    const glow = ctx.createRadialGradient(x, y, 0, x, y, r * 2.2)
    glow.addColorStop(0, isLast ? 'rgba(212,151,58,0.35)' : 'rgba(167,139,250,0.25)')
    glow.addColorStop(1, 'rgba(0,0,0,0)')
    ctx.beginPath(); ctx.arc(x, y, r * 2.2, 0, Math.PI * 2)
    ctx.fillStyle = glow; ctx.fill()

    // Main circle
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = isLast ? 'rgba(212,151,58,0.9)' : 'rgba(255,255,255,0.75)'
    ctx.fill()
    ctx.strokeStyle = isLast ? 'rgba(212,151,58,1)' : 'rgba(167,139,250,0.8)'
    ctx.lineWidth = 1.5; ctx.stroke()

    // Index label
    ctx.fillStyle = isLast ? '#1a1a0a' : '#1a1a2e'
    ctx.font = `600 ${isLast ? 10 : 8}px 'DM Sans', system-ui`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    ctx.fillText(String(i + 1), x, y)
  })
}

function draw() {
  const canvas = canvasEl.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')!
  const src = props.saliencySrc || props.imageSrc
  if (!src) return

  // If cached, draw synchronously (clearRect + drawImage in same frame, no flicker)
  const cached = cacheGet(src)
  if (cached) {
    renderFrame(ctx, canvas, cached)
    return
  }

  // First load: wait for image before clear and draw
  const img = new Image()
  img.onload = () => {
    cacheSet(src, img)
    renderFrame(ctx, canvas, img)
  }
  img.src = src
}

watch([() => props.imageSrc, () => props.saliencySrc, () => props.fixations, scale], draw, { deep: true })
watch([() => props.width, () => props.height], () => { computeScale(); draw() })
// Toggling fit mode swaps the flex/CSS sizing; recompute after layout settles.
// Display size changes are pure CSS (aspect ratio preserved), so fixation
// coordinate mapping is unaffected — only canvas resolution is refreshed here.
watch(() => props.fitView, () => { nextTick(() => { computeScale(); draw() }) })

// ── Find nearest point (for drag/delete) ───────────────────────────
function findNearest(imageX: number, imageY: number, thresholdPx = 18): number {
  const canvas = canvasEl.value
  // Convert screen pixel threshold to native image coordinate space
  const thresholdNative = canvas
    ? thresholdPx * props.nativeWidth / canvas.width
    : thresholdPx
  let best = -1
  let bestDist = thresholdNative
  props.fixations.forEach((pt, i) => {
    const d = Math.hypot(pt.x - imageX, pt.y - imageY)
    if (d < bestDist) { bestDist = d; best = i }
  })
  return best
}

// ── Mouse events ──────────────────────────────────────────────
function onMouseDown(e: MouseEvent) {
  if (props.modelName !== 'III') return
  // Read-only when saliency is shown (fixations overlay only, no editing)
  if (props.saliencySrc) return
  const { x, y } = canvasToImage(e.clientX, e.clientY)

  if (e.button === 2) {
    // Right-click: delete nearest point
    const idx = findNearest(x, y)
    if (idx >= 0) {
      const updated = props.fixations.filter((_, i) => i !== idx)
      emit('update:fixations', updated)
    }
    return
  }

  // Left-click: drag existing point or add new one
  const idx = findNearest(x, y)
  if (idx >= 0) {
    dragging.value = idx
    dragOffset.value = { x: props.fixations[idx].x - x, y: props.fixations[idx].y - y }
  } else {
    emit('update:fixations', [...props.fixations, { x, y }])
  }
}

function onMouseMove(e: MouseEvent) {
  if (dragging.value === null || props.modelName !== 'III') return
  if (dragRafId !== null) return  // Wait for next frame; drop intermediate events
  dragRafId = requestAnimationFrame(() => {
    dragRafId = null
    if (dragging.value === null) return
    const { x, y } = canvasToImage(e.clientX, e.clientY)
    const updated = [...props.fixations]
    updated[dragging.value] = {
      x: Math.round(Math.max(0, Math.min(props.nativeWidth, x + dragOffset.value.x))),
      y: Math.round(Math.max(0, Math.min(props.nativeHeight, y + dragOffset.value.y))),
    }
    emit('update:fixations', updated)
  })
}

function onMouseUp() {
  if (dragRafId !== null) { cancelAnimationFrame(dragRafId); dragRafId = null }
  dragging.value = null
}

function onContextMenu(e: MouseEvent) {
  e.preventDefault()
}

// ── Touch support ──────────────────────────────────────────────
function onTouchStart(e: TouchEvent) {
  if (props.modelName !== 'III' || e.touches.length !== 1) return
  if (props.saliencySrc) return
  const t = e.touches[0]
  const { x, y } = canvasToImage(t.clientX, t.clientY)
  const idx = findNearest(x, y)
  if (idx >= 0) {
    dragging.value = idx
    dragOffset.value = { x: props.fixations[idx].x - x, y: props.fixations[idx].y - y }
  } else {
    emit('update:fixations', [...props.fixations, { x, y }])
  }
}

function onTouchMove(e: TouchEvent) {
  if (dragging.value === null) return
  e.preventDefault()
  if (dragRafId !== null) return
  const t = e.touches[0]
  dragRafId = requestAnimationFrame(() => {
    dragRafId = null
    if (dragging.value === null) return
    const { x, y } = canvasToImage(t.clientX, t.clientY)
    const updated = [...props.fixations]
    updated[dragging.value] = {
      x: Math.round(Math.max(0, Math.min(props.nativeWidth, x + dragOffset.value.x))),
      y: Math.round(Math.max(0, Math.min(props.nativeHeight, y + dragOffset.value.y))),
    }
    emit('update:fixations', updated)
  })
}

function onTouchEnd() {
  if (dragRafId !== null) { cancelAnimationFrame(dragRafId); dragRafId = null }
  dragging.value = null
}

// ── Lifecycle ──────────────────────────────────────────────
const resizeObserver = new ResizeObserver(() => { computeScale(); draw() })

onMounted(() => {
  if (containerEl.value) resizeObserver.observe(containerEl.value)
  // Also observe the stage: in fit mode its height (the space available for the
  // canvas) can change without the container resizing, e.g. when the fixation
  // list below grows or wraps.
  if (stageEl.value) resizeObserver.observe(stageEl.value)
  computeScale()
  draw()
})

onUnmounted(() => {
  resizeObserver.disconnect()
  imgCache.clear()
})
</script>

<template>
  <div ref="containerEl" class="canvas-container" :class="{ fit: fitView }">
    <div ref="stageEl" class="canvas-stage">
      <canvas
        ref="canvasEl"
        :style="{ cursor: modelName === 'III' && !saliencySrc ? 'crosshair' : 'default' }"
        @mousedown="onMouseDown"
        @mousemove="onMouseMove"
        @mouseup="onMouseUp"
        @mouseleave="onMouseUp"
        @contextmenu="onContextMenu"
        @touchstart.passive="onTouchStart"
        @touchmove.prevent="onTouchMove"
        @touchend="onTouchEnd"
      />

      <div v-if="modelName === 'III' && !saliencySrc" class="canvas-hint">
        Left-click to add fixation · Right-click to delete · Drag to move
      </div>
      <div v-if="modelName === 'III' && saliencySrc && fixations.length > 0" class="canvas-hint canvas-hint--readonly">
        Fixations overlaid (switch to Original view to edit)
      </div>
    </div>

    <div v-if="modelName === 'III' && fixations.length > 0" class="fixation-list">
      <span v-for="(pt, i) in fixations" :key="i" class="fixation-tag">
        {{ i + 1 }}: ({{ pt.x }}, {{ pt.y }})
      </span>
      <button v-if="!saliencySrc" class="btn-clear" @click="emit('update:fixations', [])">Clear all</button>
    </div>
  </div>
</template>

<style scoped>
.canvas-container {
  position: relative; width: 100%;
  display: flex; flex-direction: column;
  /* Default ("fill width") mode: keep natural height so .workspace scrolls.
     With overflow:hidden, a flex item's automatic min-height becomes 0, which
     would otherwise compress (and clip) tall images instead of scrolling. */
  flex-shrink: 0;
  background: var(--bg-inset);
  border-radius: var(--radius-md);
  overflow: hidden;
  border: 1px solid var(--border-faint);
  box-shadow: 0 8px 40px rgba(0,0,0,0.4);
}
/* "Fit to view" mode: take the remaining workspace height and scale the image
   down to fit, so it stays fully visible without scrolling (e.g. tall images,
   or when the log panel is dragged up). Aspect ratio is preserved, so fixation
   coordinate mapping is unaffected. */
.canvas-container.fit { flex: 1 1 auto; min-height: 0; }

.canvas-stage { position: relative; width: 100%; }
.canvas-container.fit .canvas-stage {
  flex: 1; min-height: 0;
  display: flex; align-items: center; justify-content: center;
}

canvas { display: block; width: 100%; height: auto; }
.canvas-container.fit canvas {
  width: auto; height: auto;
  max-width: 100%; max-height: 100%;
}
.canvas-hint {
  position: absolute; bottom: 10px; left: 50%; transform: translateX(-50%);
  background: var(--bg-inset-deep);
  backdrop-filter: blur(8px);
  color: var(--text-muted);
  font-size: 10.5px; font-family: var(--font-body);
  padding: 5px 14px; border-radius: 20px;
  pointer-events: none; white-space: nowrap;
  border: 1px solid var(--border-faint);
  letter-spacing: 0.04em;
}
.canvas-hint--readonly {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.25);
}
.fixation-list {
  display: flex; flex-wrap: wrap; gap: 4px;
  padding: 7px 10px;
  background: var(--bg-surface);
  border-top: 1px solid var(--border-soft);
  align-items: center;
  backdrop-filter: blur(8px);
}
.fixation-tag {
  font-size: 9.5px; font-family: var(--font-mono);
  background: rgba(124,58,237,0.10);
  color: var(--text-accent);
  padding: 2px 7px; border-radius: 4px;
  border: 1px solid rgba(124,58,237,0.18);
}
.btn-clear {
  font-size: 10px; font-family: var(--font-body);
  background: rgba(225,29,72,0.07); border: 1px solid rgba(225,29,72,0.18);
  color: var(--accent-rose); padding: 2px 9px;
  border-radius: 4px; cursor: pointer; margin-left: auto;
  transition: all 0.2s;
}
.btn-clear:hover { background: rgba(225,29,72,0.14); }
</style>
