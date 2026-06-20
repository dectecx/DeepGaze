<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'

export interface Fixation {
  x: number
  y: number
}

const props = defineProps<{
  imageSrc: string       // base64 or URL
  saliencySrc?: string   // base64 overlay result
  width: number          // 當前顯示圖（原始或顯著圖）的尺寸，用於計算 canvas 大小
  height: number
  nativeWidth: number    // 原始圖尺寸（注視點座標所在的座標空間，永不改變）
  nativeHeight: number
  modelName: string
  fixations: Fixation[]
}>()

const emit = defineEmits<{
  'update:fixations': [fixations: Fixation[]]
}>()

const canvasEl = ref<HTMLCanvasElement | null>(null)
const containerEl = ref<HTMLDivElement | null>(null)

// 縮放比例（畫布顯示尺寸 / 實際圖片尺寸）
const scale = ref(1)

// 拖曳狀態
const dragging = ref<number | null>(null)  // index of fixation being dragged
const dragOffset = ref({ x: 0, y: 0 })

// 圖片快取：避免每次 draw() 都重新 new Image() → clearRect 後非同步載入造成閃爍
const imgCache = new Map<string, HTMLImageElement>()

// rAF 節流：拖曳時最多 60fps emit，避免高頻重繪
let dragRafId: number | null = null

// ── 座標轉換 ──────────────────────────────────────────────
// 注視點座標永遠在原始圖（nativeWidth x nativeHeight）的座標空間
// 無論目前顯示的是原始圖還是尺寸不同的顯著圖，都用比例映射，確保位置正確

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

// ── 計算縮放比例 ──────────────────────────────────────────
function computeScale() {
  if (!containerEl.value || !props.width) return
  const maxW = containerEl.value.clientWidth
  scale.value = Math.min(maxW / props.width, 1)
  if (canvasEl.value) {
    canvasEl.value.width = props.width * scale.value
    canvasEl.value.height = props.height * scale.value
  }
}

// ── 繪製 ──────────────────────────────────────────────────
function renderFrame(ctx: CanvasRenderingContext2D, canvas: HTMLCanvasElement, img: HTMLImageElement) {
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height)

  if (props.modelName !== 'III') return
  const pts = props.fixations
  if (pts.length === 0) return

  // 連線（漸層）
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

  // 節點
  pts.forEach((pt, i) => {
    const { x, y } = imageToCanvas(pt.x, pt.y)
    const isLast = i === pts.length - 1
    const r = isLast ? 10 : 7

    // 外光暈
    const glow = ctx.createRadialGradient(x, y, 0, x, y, r * 2.2)
    glow.addColorStop(0, isLast ? 'rgba(212,151,58,0.35)' : 'rgba(167,139,250,0.25)')
    glow.addColorStop(1, 'rgba(0,0,0,0)')
    ctx.beginPath(); ctx.arc(x, y, r * 2.2, 0, Math.PI * 2)
    ctx.fillStyle = glow; ctx.fill()

    // 主圓
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = isLast ? 'rgba(212,151,58,0.9)' : 'rgba(255,255,255,0.75)'
    ctx.fill()
    ctx.strokeStyle = isLast ? 'rgba(212,151,58,1)' : 'rgba(167,139,250,0.8)'
    ctx.lineWidth = 1.5; ctx.stroke()

    // 序號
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

  // 若快取中已有圖片，直接同步繪製（clearRect + drawImage 同一幀完成，不閃爍）
  const cached = imgCache.get(src)
  if (cached) {
    renderFrame(ctx, canvas, cached)
    return
  }

  // 首次載入：等圖片載入後才清除並繪製
  const img = new Image()
  img.onload = () => {
    imgCache.set(src, img)
    renderFrame(ctx, canvas, img)
  }
  img.src = src
}

watch([() => props.imageSrc, () => props.saliencySrc, () => props.fixations, scale], draw, { deep: true })
watch([() => props.width, () => props.height], () => { computeScale(); draw() })

// ── 找最近的點（用於拖曳/刪除） ───────────────────────────
function findNearest(imageX: number, imageY: number, thresholdPx = 18): number {
  const canvas = canvasEl.value
  // 將螢幕像素門檻換算成原始圖座標空間的距離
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

// ── 滑鼠事件 ──────────────────────────────────────────────
function onMouseDown(e: MouseEvent) {
  if (props.modelName !== 'III') return
  // 顯示顯著圖時為唯讀（注視點僅供疊加顯示，不允許編輯）
  if (props.saliencySrc) return
  const { x, y } = canvasToImage(e.clientX, e.clientY)

  if (e.button === 2) {
    // 右鍵刪除最近點
    const idx = findNearest(x, y)
    if (idx >= 0) {
      const updated = props.fixations.filter((_, i) => i !== idx)
      emit('update:fixations', updated)
    }
    return
  }

  // 左鍵：看是否點到現有點（拖曳），否則新增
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
  if (dragRafId !== null) return  // 等待下一幀，丟棄中間多餘的事件
  dragRafId = requestAnimationFrame(() => {
    dragRafId = null
    if (dragging.value === null) return
    const { x, y } = canvasToImage(e.clientX, e.clientY)
    const updated = [...props.fixations]
    updated[dragging.value] = {
      x: Math.round(Math.max(0, Math.min(props.width, x + dragOffset.value.x))),
      y: Math.round(Math.max(0, Math.min(props.height, y + dragOffset.value.y))),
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

// ── 觸控支援 ──────────────────────────────────────────────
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
      x: Math.round(Math.max(0, Math.min(props.width, x + dragOffset.value.x))),
      y: Math.round(Math.max(0, Math.min(props.height, y + dragOffset.value.y))),
    }
    emit('update:fixations', updated)
  })
}

function onTouchEnd() {
  if (dragRafId !== null) { cancelAnimationFrame(dragRafId); dragRafId = null }
  dragging.value = null
}

// ── 生命週期 ──────────────────────────────────────────────
const resizeObserver = new ResizeObserver(() => { computeScale(); draw() })

onMounted(() => {
  if (containerEl.value) resizeObserver.observe(containerEl.value)
  computeScale()
  draw()
})

onUnmounted(() => resizeObserver.disconnect())
</script>

<template>
  <div ref="containerEl" class="canvas-container">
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
      左鍵點擊新增注視點 ・ 右鍵刪除 ・ 拖曳移動
    </div>
    <div v-if="modelName === 'III' && saliencySrc && fixations.length > 0" class="canvas-hint canvas-hint--readonly">
      注視點疊加顯示中（如需編輯請切換至「原始」視圖）
    </div>

    <div v-if="modelName === 'III' && fixations.length > 0" class="fixation-list">
      <span v-for="(pt, i) in fixations" :key="i" class="fixation-tag">
        {{ i + 1 }}: ({{ pt.x }}, {{ pt.y }})
      </span>
      <button v-if="!saliencySrc" class="btn-clear" @click="emit('update:fixations', [])">清除全部</button>
    </div>
  </div>
</template>

<style scoped>
.canvas-container {
  position: relative; width: 100%;
  background: rgba(0,0,0,0.4);
  border-radius: var(--radius-md);
  overflow: hidden;
  border: 1px solid var(--border-faint);
  box-shadow: 0 8px 40px rgba(0,0,0,0.4);
}
canvas { display: block; width: 100%; height: auto; }
.canvas-hint {
  position: absolute; bottom: 10px; left: 50%; transform: translateX(-50%);
  background: rgba(7,7,13,0.8);
  backdrop-filter: blur(8px);
  color: var(--text-muted);
  font-size: 10.5px; font-family: var(--font-body);
  padding: 5px 14px; border-radius: 20px;
  pointer-events: none; white-space: nowrap;
  border: 1px solid var(--border-faint);
  letter-spacing: 0.04em;
}
.canvas-hint--readonly {
  color: rgba(167,139,250,0.7);
  border-color: rgba(167,139,250,0.2);
  background: rgba(7,7,13,0.85);
}
.fixation-list {
  display: flex; flex-wrap: wrap; gap: 4px;
  padding: 7px 10px;
  background: rgba(0,0,0,0.55);
  border-top: 1px solid var(--border-faint);
  align-items: center;
  backdrop-filter: blur(8px);
}
.fixation-tag {
  font-size: 9.5px; font-family: var(--font-mono);
  background: rgba(167,139,250,0.08);
  color: var(--text-accent);
  padding: 2px 7px; border-radius: 4px;
  border: 1px solid rgba(167,139,250,0.12);
}
.btn-clear {
  font-size: 10px; font-family: var(--font-body);
  background: rgba(251,113,133,0.08); border: 1px solid rgba(251,113,133,0.15);
  color: var(--accent-rose); padding: 2px 9px;
  border-radius: 4px; cursor: pointer; margin-left: auto;
  transition: all 0.2s;
}
.btn-clear:hover { background: rgba(251,113,133,0.15); }
</style>
