<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'

export interface Fixation {
  x: number
  y: number
}

const props = defineProps<{
  imageSrc: string       // base64 or URL
  saliencySrc?: string   // base64 overlay result
  width: number
  height: number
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

// ── 座標轉換 ──────────────────────────────────────────────
function canvasToImage(cx: number, cy: number): Fixation {
  const rect = canvasEl.value!.getBoundingClientRect()
  return {
    x: Math.round((cx - rect.left) / scale.value),
    y: Math.round((cy - rect.top) / scale.value),
  }
}

function imageToCanvas(ix: number, iy: number): { x: number; y: number } {
  return { x: ix * scale.value, y: iy * scale.value }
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
function draw() {
  const canvas = canvasEl.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')!
  ctx.clearRect(0, 0, canvas.width, canvas.height)

  // 畫底圖（顯著圖或原圖）
  const src = props.saliencySrc || props.imageSrc
  if (!src) return

  const img = new Image()
  img.onload = () => {
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)

    // 只有 III 模型才畫眼動點
    if (props.modelName !== 'III') return
    const pts = props.fixations
    if (pts.length === 0) return

    // 畫連線
    ctx.beginPath()
    ctx.strokeStyle = 'rgba(255,255,255,0.85)'
    ctx.lineWidth = 2
    const p0 = imageToCanvas(pts[0].x, pts[0].y)
    ctx.moveTo(p0.x, p0.y)
    for (let i = 1; i < pts.length; i++) {
      const p = imageToCanvas(pts[i].x, pts[i].y)
      ctx.lineTo(p.x, p.y)
    }
    ctx.stroke()

    // 畫節點
    pts.forEach((pt, i) => {
      const { x, y } = imageToCanvas(pt.x, pt.y)
      const isLast = i === pts.length - 1

      // 外圓
      ctx.beginPath()
      ctx.arc(x, y, isLast ? 12 : 8, 0, Math.PI * 2)
      ctx.fillStyle = isLast ? 'rgba(255,220,0,0.9)' : 'rgba(255,255,255,0.7)'
      ctx.fill()
      ctx.strokeStyle = isLast ? '#FF8C00' : '#333'
      ctx.lineWidth = 2
      ctx.stroke()

      // 序號
      ctx.fillStyle = isLast ? '#333' : '#222'
      ctx.font = `bold ${isLast ? 11 : 9}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(String(i + 1), x, y)
    })
  }
  img.src = src
}

watch([() => props.imageSrc, () => props.saliencySrc, () => props.fixations, scale], draw, { deep: true })
watch([() => props.width, () => props.height], () => { computeScale(); draw() })

// ── 找最近的點（用於拖曳/刪除） ───────────────────────────
function findNearest(imageX: number, imageY: number, threshold = 18): number {
  let best = -1
  let bestDist = threshold / scale.value
  props.fixations.forEach((pt, i) => {
    const d = Math.hypot(pt.x - imageX, pt.y - imageY)
    if (d < bestDist) { bestDist = d; best = i }
  })
  return best
}

// ── 滑鼠事件 ──────────────────────────────────────────────
function onMouseDown(e: MouseEvent) {
  if (props.modelName !== 'III') return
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
  const { x, y } = canvasToImage(e.clientX, e.clientY)
  const updated = [...props.fixations]
  updated[dragging.value] = {
    x: Math.round(Math.max(0, Math.min(props.width, x + dragOffset.value.x))),
    y: Math.round(Math.max(0, Math.min(props.height, y + dragOffset.value.y))),
  }
  emit('update:fixations', updated)
}

function onMouseUp() {
  dragging.value = null
}

function onContextMenu(e: MouseEvent) {
  e.preventDefault()
}

// ── 觸控支援 ──────────────────────────────────────────────
function onTouchStart(e: TouchEvent) {
  if (props.modelName !== 'III' || e.touches.length !== 1) return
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
  const t = e.touches[0]
  const { x, y } = canvasToImage(t.clientX, t.clientY)
  const updated = [...props.fixations]
  updated[dragging.value] = {
    x: Math.round(Math.max(0, Math.min(props.width, x + dragOffset.value.x))),
    y: Math.round(Math.max(0, Math.min(props.height, y + dragOffset.value.y))),
  }
  emit('update:fixations', updated)
}

function onTouchEnd() { dragging.value = null }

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
      :style="{ cursor: modelName === 'III' ? 'crosshair' : 'default' }"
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

    <div v-if="modelName === 'III' && fixations.length > 0" class="fixation-list">
      <span v-for="(pt, i) in fixations" :key="i" class="fixation-tag">
        {{ i + 1 }}: ({{ pt.x }}, {{ pt.y }})
      </span>
      <button class="btn-clear" @click="emit('update:fixations', [])">清除全部</button>
    </div>
  </div>
</template>

<style scoped>
.canvas-container {
  position: relative;
  width: 100%;
  background: #111;
  border-radius: 8px;
  overflow: hidden;
}
canvas {
  display: block;
  width: 100%;
  height: auto;
}
.canvas-hint {
  position: absolute;
  bottom: 8px;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(0,0,0,0.65);
  color: #ccc;
  font-size: 11px;
  padding: 4px 10px;
  border-radius: 20px;
  pointer-events: none;
  white-space: nowrap;
}
.fixation-list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  padding: 6px 8px;
  background: rgba(0,0,0,0.5);
  align-items: center;
}
.fixation-tag {
  font-size: 10px;
  background: rgba(255,255,255,0.15);
  color: #eee;
  padding: 2px 6px;
  border-radius: 4px;
  font-family: monospace;
}
.btn-clear {
  font-size: 10px;
  background: rgba(220,60,60,0.7);
  color: #fff;
  border: none;
  padding: 2px 8px;
  border-radius: 4px;
  cursor: pointer;
  margin-left: auto;
}
.btn-clear:hover { background: rgba(220,60,60,1); }
</style>
