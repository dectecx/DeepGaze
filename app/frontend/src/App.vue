<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import ImageCanvas from './components/ImageCanvas.vue'
import type { Fixation } from './components/ImageCanvas.vue'
import ModelConfig from './components/ModelConfig.vue'
import type { ModelConfig as ModelConfigType } from './components/ModelConfig.vue'
import BatchResultsGrid from './components/BatchResultsGrid.vue'
import type { BatchResultItem } from './components/BatchResultsGrid.vue'
import UploadStoragePanel from './components/UploadStoragePanel.vue'
import type { InferHistoryItem } from './components/InferenceHistory.vue'
import BottomDock from './components/BottomDock.vue'
import { useLogSocket } from './composables/useLogSocket'
import { getSystemInfo, getUploadsStatus, uploadImage, runBatchInference, deleteUpload, getStats, recordVisit, getErrorMessage, type UploadsStatus, type BatchInferResultItem, type Stats } from './api/deepgaze'

// Minimal View Transitions API surface (not in older TS DOM lib versions)
interface ViewTransition {
  ready: Promise<void>
  finished: Promise<void>
}
type DocumentWithViewTransition = Document & {
  startViewTransition(callback: () => void): ViewTransition
}

const uploadLimits = ref<UploadsStatus | null>(null)
const storagePanel = ref<InstanceType<typeof UploadStoragePanel> | null>(null)
const bottomDock = ref<InstanceType<typeof BottomDock> | null>(null)

const WS_URL = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/log`
const { logs, connected, addLog, clearLogs, onBatchProgress, onUploadsChanged, onStats } = useLogSocket(WS_URL)

// ── Usage stats (online / cumulative visits / cumulative analyses) ──
const stats = ref<Stats>({ online: 0, total_visits: 0, total_analyses: 0 })
onStats((s) => { stats.value = s })

// A visit counts at most once per 4h per browser: returning to the same tab
// hours later (or after closing/reopening) re-counts, but reloads do not.
const VISIT_DEDUP_MS = 4 * 60 * 60 * 1000
const VISIT_KEY = 'dg-last-visit'

async function recordVisitIfNeeded() {
  let last = 0
  try { last = Number(localStorage.getItem(VISIT_KEY)) || 0 } catch { /* ignore */ }
  const now = Date.now()
  try {
    if (!last || now - last >= VISIT_DEDUP_MS) {
      stats.value = await recordVisit()
      try { localStorage.setItem(VISIT_KEY, String(now)) } catch { /* ignore */ }
    } else {
      stats.value = await getStats()
    }
  } catch { /* backend may be starting; WS stats will catch up */ }
}

const statVisits = computed(() => stats.value.total_visits.toLocaleString())
const statAnalyses = computed(() => stats.value.total_analyses.toLocaleString())

const config = ref<ModelConfigType>({ model: 'IIE', device: 'cpu', resize: 1024, pixel_per_dva: 35.0, overlay_alpha: 0.5, include_raw_saliency: false })

// ── Theme toggle ─────────────────────────────────────────────
const isDark = ref(true)
const isTransitioning = ref(false)

function initTheme() {
  const saved = localStorage.getItem('dg-theme')
  isDark.value = saved ? saved === 'dark' : true
  applyTheme()
}
function applyTheme() {
  document.documentElement.classList.toggle('dark', isDark.value)
  document.documentElement.classList.toggle('light', !isDark.value)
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
      localStorage.setItem('dg-theme', newDark ? 'dark' : 'light')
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
  // TypeScript narrowing workaround after 'startViewTransition' in document check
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
  localStorage.setItem('dg-theme', newDark ? 'dark' : 'light')
  applyTheme()

  // 4. Remove div after animation ends
  await new Promise(r => setTimeout(r, 200))
  body.removeChild(ripple)
  isTransitioning.value = false
}

const hasCuda = ref(false)
async function loadUploadLimits() {
  try {
    uploadLimits.value = await getUploadsStatus()
  } catch { /* backend may be starting */ }
}

onMounted(async () => {
  initTheme()
  recordVisitIfNeeded()
  await loadUploadLimits()
  try {
    const info = await getSystemInfo()
    hasCuda.value = info.cuda_available
    if (info.cuda_available) addLog('[System] CUDA GPU detected; you can switch to GPU acceleration')
    else addLog('[System] No CUDA GPU detected; using CPU mode')
  } catch { addLog('[System] Connecting to backend...', 'warn') }
})

const fileId = ref(''); const imageSrc = ref(''); const imageW = ref(0); const imageH = ref(0); const imageFilename = ref('')
const saliencySrc = ref(''); const saliencyRawSrc = ref(''); const inferredW = ref(0); const inferredH = ref(0)
const fixations = ref<Fixation[]>([])
const loading = ref(false); const uploading = ref(false); const isDraggingOver = ref(false)
const viewTab = ref<'original' | 'saliency' | 'raw'>('original')

// Model that the canvas should reflect: the live selection while composing a
// new inference, or the saved model when viewing a past result. This keeps the
// read-only fixation overlay tied to each result's own model (FE-12 restore),
// instead of the current config.model.
const viewingModel = ref<string>(config.value.model)
watch(() => config.value.model, (m) => {
  // Only follow the live selection while composing (no result shown), so III
  // fixation editing toggles; while a result is displayed keep its own model.
  if (!saliencySrc.value) viewingModel.value = m
})

// Image sizing: "fit to view" scales the image to the visible area; otherwise
// it fills width and the workspace scrolls. Persisted across sessions.
const fitView = ref(localStorage.getItem('dg-fit-view') !== '0')
function toggleFitView() {
  fitView.value = !fitView.value
  localStorage.setItem('dg-fit-view', fitView.value ? '1' : '0')
}

interface UploadedImage {
  file_id: string
  filename: string
  preview: string
  width: number
  height: number
}

const batchUploads = ref<UploadedImage[]>([])
const batchResults = ref<BatchResultItem[]>([])
const batchHistoryPushed = ref(new Set<string>())
const workspaceView = ref<'single' | 'batch'>('single')

const hasBatchQueue = computed(() => batchResults.value.length > 0)
const pendingBatchCount = computed(() => batchResults.value.filter(r => r.status === 'pending').length)
const hasPendingBatch = computed(() => pendingBatchCount.value > 0)
const runButtonLabel = computed(() => {
  const n = pendingBatchCount.value
  if (n <= 1) return 'Run Analysis'
  return 'Run Batch Analysis'
})

const HISTORY_MAX = 30
const history = ref<InferHistoryItem[]>([])
const activeHistoryId = ref<string | null>(null)

const canInfer = computed(() => {
  if (loading.value || uploading.value) return false
  return hasPendingBatch.value
})
const displayW = computed(() => (viewTab.value !== 'original' && inferredW.value) ? inferredW.value : imageW.value)
const displayH = computed(() => (viewTab.value !== 'original' && inferredH.value) ? inferredH.value : imageH.value)
const activeDisplaySrc = computed(() => {
  if (viewTab.value === 'saliency') return saliencySrc.value
  if (viewTab.value === 'raw') return saliencyRawSrc.value
  return ''
})
const batchProgressLabel = computed(() => {
  const running = batchResults.value.filter(r => r.status === 'running').length
  const done = batchResults.value.filter(r => r.status === 'ok' || r.status === 'error').length
  if (!loading.value || !hasBatchQueue.value) return ''
  return `${done} / ${batchResults.value.length}${running ? ' · processing' : ''}`
})

const showBatchHistoryHint = computed(() => {
  if (!hasBatchQueue.value || loading.value || workspaceView.value !== 'batch') return false
  const results = batchResults.value
  if (!results.length) return false
  return results.every(r => r.status === 'ok' || r.status === 'error')
})

const batchInfoTooltip = computed(() => {
  const limits = uploadLimits.value
  const maxFiles = limits?.batch_max_files ?? 20
  const maxMb = limits?.max_file_mb ?? '—'
  return [
    'Batch: select multiple files (Ctrl/Shift+click) or drag several images at once.',
    `Up to ${maxFiles} images per batch · max ${maxMb} MB/file`,
  ].join('\n')
})

function resetSingleState() {
  fileId.value = ''; imageSrc.value = ''; imageW.value = 0; imageH.value = 0; imageFilename.value = ''
  saliencySrc.value = ''; saliencyRawSrc.value = ''; inferredW.value = 0; inferredH.value = 0
  fixations.value = []; viewTab.value = 'original'
  viewingModel.value = config.value.model
}


function removeBatchItemLocal(targetFileId: string) {
  batchResults.value = batchResults.value.filter(r => r.file_id !== targetFileId)
  batchUploads.value = batchUploads.value.filter(u => u.file_id !== targetFileId)
  if (!batchResults.value.length) {
    resetSingleState()
    workspaceView.value = 'single'
    return
  }
  if (workspaceView.value === 'single' && fileId.value === targetFileId) {
    showSingleFromBatch(batchResults.value[0].file_id)
  }
}

function migrateCurrentSingleToBatch() {
  if (!fileId.value) return
  if (batchResults.value.some(r => r.file_id === fileId.value)) return

  const upload: UploadedImage = {
    file_id: fileId.value,
    filename: imageFilename.value,
    preview: imageSrc.value,
    width: imageW.value,
    height: imageH.value,
  }
  batchUploads.value.push(upload)
  const analyzed = !!saliencySrc.value
  batchResults.value.push({
    file_id: upload.file_id,
    filename: upload.filename,
    preview: upload.preview,
    status: analyzed ? 'ok' : 'pending',
    saliency: saliencySrc.value || undefined,
    original: analyzed ? imageSrc.value : undefined,
    saliency_raw: saliencyRawSrc.value || undefined,
    width: analyzed ? (inferredW.value || upload.width) : undefined,
    height: analyzed ? (inferredH.value || upload.height) : undefined,
  })
}

function showSingleFromBatch(targetFileId: string) {
  const upload = batchUploads.value.find(u => u.file_id === targetFileId)
  const result = batchResults.value.find(r => r.file_id === targetFileId)
  if (!upload) return

  fileId.value = upload.file_id
  imageFilename.value = upload.filename
  imageW.value = result?.width ?? upload.width
  imageH.value = result?.height ?? upload.height
  imageSrc.value = result?.original ?? upload.preview
  if (result?.status === 'ok' && result.saliency) {
    saliencySrc.value = result.saliency
    saliencyRawSrc.value = result.saliency_raw ?? ''
    inferredW.value = result.width ?? upload.width
    inferredH.value = result.height ?? upload.height
    viewTab.value = 'saliency'
  } else {
    saliencySrc.value = ''
    saliencyRawSrc.value = ''
    inferredW.value = 0
    inferredH.value = 0
    viewTab.value = 'original'
  }
  fixations.value = []
  viewingModel.value = config.value.model
  activeHistoryId.value = null
  workspaceView.value = 'single'
}

function showBatchView() {
  workspaceView.value = 'batch'
}

function openBatchItemSingle(targetFileId: string) {
  showSingleFromBatch(targetFileId)
}

function genId(): string {
  // crypto.randomUUID() is only available in secure contexts (HTTPS / localhost);
  // fall back to a timestamp + random suffix when accessed over plain HTTP by IP.
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

function pushHistory(entry: Omit<InferHistoryItem, 'id' | 'timestamp'>) {
  const item: InferHistoryItem = {
    ...entry,
    id: genId(),
    timestamp: Date.now(),
  }
  history.value.unshift(item)
  if (history.value.length > HISTORY_MAX) history.value.pop()
  activeHistoryId.value = item.id
  return item
}

function selectHistory(id: string) {
  const item = history.value.find(h => h.id === id)
  if (!item) return
  activeHistoryId.value = id
  workspaceView.value = 'single'
  imageSrc.value = item.original
  imageW.value = item.nativeWidth
  imageH.value = item.nativeHeight
  imageFilename.value = item.filename
  saliencySrc.value = item.saliency
  saliencyRawSrc.value = item.saliencyRaw
  inferredW.value = item.width
  inferredH.value = item.height
  fixations.value = [...item.fixations]
  viewingModel.value = item.model
  viewTab.value = item.saliency ? 'saliency' : 'original'
}

function clearHistory() {
  history.value = []
  activeHistoryId.value = null
}

function applyBatchProgress(fileId: string, status: BatchResultItem['status'], error?: string) {
  const idx = batchResults.value.findIndex(r => r.file_id === fileId)
  if (idx >= 0) {
    batchResults.value[idx] = { ...batchResults.value[idx], status, error }
  }
}

function applyBatchResultItem(item: BatchInferResultItem) {
  const idx = batchResults.value.findIndex(r => r.file_id === item.file_id)
  if (idx < 0) return
  const prev = batchResults.value[idx]
  batchResults.value[idx] = {
    ...prev,
    status: item.status === 'ok' ? 'ok' : 'error',
    error: item.error,
    saliency: item.saliency ?? prev.saliency,
    original: item.original ?? prev.original,
    saliency_raw: item.saliency_raw ?? prev.saliency_raw,
    width: item.width ?? prev.width,
    height: item.height ?? prev.height,
  }
  if (item.status === 'ok' && item.saliency && item.original) {
    if (!batchHistoryPushed.value.has(item.file_id)) {
      batchHistoryPushed.value.add(item.file_id)
      const upload = batchUploads.value.find(u => u.file_id === item.file_id)
      pushHistory({
        filename: upload?.filename ?? item.file_id,
        model: config.value.model,
        thumbnail: item.saliency,
        original: item.original,
        saliency: item.saliency,
        saliencyRaw: item.saliency_raw ?? '',
        width: item.width ?? upload?.width ?? 0,
        height: item.height ?? upload?.height ?? 0,
        nativeWidth: upload?.width ?? item.width ?? 0,
        nativeHeight: upload?.height ?? item.height ?? 0,
        fixations: [],
      })
    }
  }
  if (workspaceView.value === 'single' && fileId.value === item.file_id && item.status === 'ok') {
    showSingleFromBatch(item.file_id)
  }
}

onBatchProgress((p) => {
  if (!hasBatchQueue.value) return
  if (!batchResults.value.some(r => r.file_id === p.file_id)) return
  if (p.status === 'running') applyBatchProgress(p.file_id, 'running')
  else if (p.status === 'done') {
    applyBatchResultItem({
      file_id: p.file_id,
      status: 'ok',
      saliency: p.saliency,
      original: p.original,
      saliency_raw: p.saliency_raw,
      width: p.width,
      height: p.height,
    })
  } else if (p.status === 'error') {
    if (p.error === 'Cancelled') {
      removeBatchItemLocal(p.file_id)
    } else {
      applyBatchResultItem({ file_id: p.file_id, status: 'error', error: p.error })
    }
  }
})

// The upload dir is shared across sessions; when any client cleans/deletes/uploads,
// refresh storage everywhere and surface a log for destructive cleanups.
onUploadsChanged((p) => {
  loadUploadLimits()
  storagePanel.value?.refresh()
  if (p.reason === 'cleanup') {
    if (p.deleted_count && p.deleted_count > 0) {
      const freedMb = ((p.freed_bytes ?? 0) / (1024 * 1024)).toFixed(1)
      addLog(`[Storage] Uploads cleaned: removed ${p.deleted_count} file(s), freed ${freedMb} MB · ${p.file_count} remaining`)
    } else {
      addLog(`[Storage] Cleanup ran: no files removed · ${p.file_count} remaining`, 'warn')
    }
  }
})

function validateFilesBeforeUpload(files: File[]): string | null {
  const limits = uploadLimits.value
  if (!limits) return null

  if (batchResults.value.length + files.length > limits.batch_max_files) {
    return `At most ${limits.batch_max_files} images per batch (queue ${batchResults.value.length}, selected ${files.length})`
  }

  const maxFileBytes = limits.max_file_mb * 1024 * 1024
  const maxTotalBytes = limits.max_total_mb * 1024 * 1024
  let newBytes = 0

  for (const file of files) {
    if (file.size > maxFileBytes) {
      return `"${file.name}" exceeds ${limits.max_file_mb} MB per-file limit`
    }
    newBytes += file.size
  }

  const projected = limits.total_bytes + newBytes
  if (projected > maxTotalBytes) {
    const needMb = ((projected - maxTotalBytes) / (1024 * 1024)).toFixed(1)
    return `Upload would exceed ${limits.max_total_mb} MB storage cap by ~${needMb} MB. Run cleanup first.`
  }

  return null
}

async function handleFiles(raw: FileList | File[]) {
  const files = Array.from(raw).filter(f => f.type.startsWith('image/'))
  if (!files.length) return

  await loadUploadLimits()
  const validationError = validateFilesBeforeUpload(files)
  if (validationError) {
    addLog(`[Error] ${validationError}`, 'error')
    return
  }

  uploading.value = true
  migrateCurrentSingleToBatch()

  try {
    let added = 0
    for (const file of files) {
      addLog(`[Upload] ${file.name}`)
      const data = await uploadImage(file)
      batchUploads.value.push({
        file_id: data.file_id,
        filename: data.filename,
        preview: data.preview,
        width: data.width,
        height: data.height,
      })
      batchResults.value.push({
        file_id: data.file_id,
        filename: data.filename,
        preview: data.preview,
        status: 'pending' as const,
      })
      added++
    }

    if (loading.value || batchResults.value.length > 1) {
      workspaceView.value = 'batch'
    } else if (batchResults.value.length === 1) {
      showSingleFromBatch(batchResults.value[0].file_id)
    }

    addLog(`[Done] ${added} image(s) added to queue (${batchResults.value.length} total)`)
    await loadUploadLimits()
    storagePanel.value?.refresh()
  } catch (e: unknown) {
    addLog(`[Error] Upload failed: ${getErrorMessage(e)}`, 'error')
  } finally {
    uploading.value = false
  }
}

const fileInput = ref<HTMLInputElement | null>(null)
function triggerFilePicker() {
  fileInput.value?.click()
}

function onFileInput(e: Event) {
  const input = e.target as HTMLInputElement
  const list = input.files
  if (list?.length) handleFiles(list)
  input.value = ''
}
function onDrop(e: DragEvent) {
  isDraggingOver.value = false
  const list = e.dataTransfer?.files
  if (list?.length) handleFiles(list)
}

async function runInfer() {
  if (!canInfer.value) return
  return runBatchInfer()
}

async function runBatchInfer() {
  const pendingIds = batchResults.value.filter(r => r.status === 'pending').map(r => r.file_id)
  if (!pendingIds.length) return
  loading.value = true
  addLog(`[Batch] Starting analysis on ${pendingIds.length} pending image(s) · DeepGaze${config.value.model}`)
  try {
    const data = await runBatchInference({
      file_ids: pendingIds,
      model: config.value.model,
      device: config.value.device,
      resize: config.value.resize,
      pixel_per_dva: config.value.pixel_per_dva,
      overlay_alpha: config.value.overlay_alpha,
      include_raw_saliency: config.value.include_raw_saliency,
      fixations: [],
    })
    for (const item of data.results) applyBatchResultItem(item)
    addLog(`[Batch Done] ${data.completed}/${data.total} succeeded`)
    if (data.completed > 0) bottomDock.value?.focusTab('history')
  } catch (e: unknown) {
    addLog(`[Error] ${getErrorMessage(e)}`, 'error')
  } finally {
    loading.value = false
  }
}

function focusHistoryDock() {
  bottomDock.value?.focusTab('history')
}

async function cancelBatchItem(targetFileId: string) {
  const item = batchResults.value.find(r => r.file_id === targetFileId)
  if (!item || item.status !== 'pending') return
  try {
    await deleteUpload(targetFileId)
    removeBatchItemLocal(targetFileId)
    addLog(`[Cancel] Removed ${item.filename} from queue`)
    await loadUploadLimits()
    storagePanel.value?.refresh()
  } catch (e: unknown) {
    addLog(`[Error] Cancel failed: ${getErrorMessage(e)}`, 'error')
  }
}

async function cancelAllPending() {
  const pending = batchResults.value.filter(r => r.status === 'pending')
  if (!pending.length) return
  for (const item of pending) {
    try { await deleteUpload(item.file_id) } catch { /* best effort */ }
  }
  batchResults.value = batchResults.value.filter(r => r.status !== 'pending')
  batchUploads.value = batchUploads.value.filter(u => batchResults.value.some(r => r.file_id === u.file_id))
  if (!batchResults.value.length) {
    resetSingleState()
    workspaceView.value = 'single'
  } else if (workspaceView.value === 'single' && !batchResults.value.some(r => r.file_id === fileId.value)) {
    showSingleFromBatch(batchResults.value[0].file_id)
  }
  addLog(`[Cancel] Removed ${pending.length} pending image(s) from queue`)
  await loadUploadLimits()
  storagePanel.value?.refresh()
}

function clearCompletedBatch() {
  const before = batchResults.value.length
  batchResults.value = batchResults.value.filter(r => r.status === 'pending' || r.status === 'running')
  batchUploads.value = batchUploads.value.filter(u => batchResults.value.some(r => r.file_id === u.file_id))
  if (!batchResults.value.length) {
    resetSingleState()
    workspaceView.value = 'single'
  }
  const removed = before - batchResults.value.length
  if (removed) addLog(`[Batch] Cleared ${removed} completed item(s) from queue`)
}

function downloadSaliency() {
  const src = activeDisplaySrc.value
  if (!src) return
  const suffix = viewTab.value === 'raw' ? 'saliency_raw' : 'saliency'
  const model = history.value.find(h => h.id === activeHistoryId.value)?.model ?? config.value.model
  const a = document.createElement('a')
  a.href = src
  a.download = `${imageFilename.value}_${suffix}_${model}.png`
  a.click()
}
</script>

<template>
  <div class="app">
    <header class="topbar">
      <div class="topbar-brand">
        <div class="brand-mark">
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
            <circle cx="10" cy="10" r="8" stroke="currentColor" stroke-width="1" opacity="0.4"/>
            <circle cx="10" cy="10" r="4" fill="currentColor" opacity="0.85"/>
            <circle cx="10" cy="10" r="1.2" fill="var(--bg-base)"/>
          </svg>
        </div>
        <span class="brand-name">DeepGaze</span>
        <span class="brand-sep"></span>
        <span class="brand-sub">Visual Saliency Analysis</span>
      </div>
      <div class="topbar-right">
        <!-- Theme toggle -->
        <button class="theme-toggle" @click="toggleTheme($event)" :title="isDark ? 'Switch to light mode' : 'Switch to dark mode'">
          <transition name="icon-swap" mode="out-in">
            <svg v-if="isDark" key="sun" width="16" height="16" viewBox="0 0 16 16" fill="none">
              <circle cx="8" cy="8" r="3" stroke="currentColor" stroke-width="1.3"/>
              <path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3.05 3.05l1.06 1.06M11.89 11.89l1.06 1.06M3.05 12.95l1.06-1.06M11.89 4.11l1.06-1.06" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
            </svg>
            <svg v-else key="moon" width="16" height="16" viewBox="0 0 16 16" fill="none">
              <path d="M13.5 9.5A6 6 0 016.5 2.5a6 6 0 100 11 6 6 0 007-4z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>
            </svg>
          </transition>
        </button>
        <div class="stat-pills">
          <span class="stat-pill online" title="People online now">
            <span class="stat-live-dot"></span>
            <span class="stat-num">{{ stats.online }}</span>
            <span class="stat-cap">online</span>
          </span>
          <span class="stat-pill" :title="`${statVisits} total visits`">
            <svg width="12" height="12" viewBox="0 0 14 14" fill="none" aria-hidden="true">
              <path d="M1 7s2.2-4 6-4 6 4 6 4-2.2 4-6 4-6-4-6-4z" stroke="currentColor" stroke-width="1.1"/>
              <circle cx="7" cy="7" r="1.7" stroke="currentColor" stroke-width="1.1"/>
            </svg>
            <span class="stat-num">{{ statVisits }}</span>
          </span>
          <span class="stat-pill" :title="`${statAnalyses} images analyzed`">
            <svg width="12" height="12" viewBox="0 0 14 14" fill="none" aria-hidden="true">
              <rect x="1.5" y="2.5" width="11" height="9" rx="1.3" stroke="currentColor" stroke-width="1.1"/>
              <path d="M2 9.5l3-2.6 2.3 2 2.2-1.6 2.3 2" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
              <circle cx="5" cy="5.2" r="0.9" fill="currentColor"/>
            </svg>
            <span class="stat-num">{{ statAnalyses }}</span>
          </span>
        </div>
        <div class="ws-badge" :class="connected ? 'on' : 'off'">
          <span class="ws-dot"></span>
          <span>{{ connected ? 'Connected' : 'Offline' }}</span>
        </div>
      </div>
    </header>

    <main class="layout">
      <aside class="sidebar">
        <div class="sidebar-inner">

          <!-- Upload -->
          <div class="upload-zone-wrap">
            <span v-if="!hasBatchQueue" class="batch-info-wrap">
              <button
                type="button"
                class="batch-info-btn"
                aria-label="Batch upload info"
                @click.stop
              >
                <svg width="13" height="13" viewBox="0 0 13 13" fill="none" aria-hidden="true">
                  <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
                  <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
                </svg>
              </button>
              <span role="tooltip" class="batch-info-tooltip">{{ batchInfoTooltip }}</span>
            </span>
            <div class="upload-zone" :class="{ over: isDraggingOver, filled: hasBatchQueue || !!imageSrc }"
              role="button" tabindex="0"
              :aria-label="hasBatchQueue || imageSrc ? 'Add more images' : 'Upload image, choose files'"
              @dragover.prevent="isDraggingOver = true"
              @dragleave="isDraggingOver = false"
              @drop.prevent="onDrop"
              @click="triggerFilePicker"
              @keydown.enter.prevent="triggerFilePicker"
              @keydown.space.prevent="triggerFilePicker">
            <input ref="fileInput" type="file" accept="image/*" multiple hidden @change="onFileInput" />
            <template v-if="!hasBatchQueue">
              <svg class="upload-icon-svg" width="28" height="28" viewBox="0 0 28 28" fill="none">
                <rect x="3" y="7" width="22" height="16" rx="2" stroke="currentColor" stroke-width="1.1"/>
                <circle cx="10.5" cy="13.5" r="2.2" stroke="currentColor" stroke-width="1.1"/>
                <path d="M3 19.5l6-5 4.5 4.5 3.5-3.5 7 4.5" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
                <path d="M18 3l0 6M15.5 5.5L18 3l2.5 2.5" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <p class="up-title">Upload Image(s)</p>
              <p class="up-sub">Drag & drop or click · Ctrl/Shift+click for batch · JPG PNG WEBP</p>
            </template>
            <template v-else>
              <svg class="upload-icon-svg" width="28" height="28" viewBox="0 0 28 28" fill="none">
                <rect x="3" y="7" width="22" height="16" rx="2" stroke="currentColor" stroke-width="1.1"/>
                <circle cx="10.5" cy="13.5" r="2.2" stroke="currentColor" stroke-width="1.1"/>
                <path d="M3 19.5l6-5 4.5 4.5 3.5-3.5 7 4.5" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
              </svg>
              <p class="up-title">Queue · {{ batchUploads.length }} images</p>
              <p class="up-sub">{{ pendingBatchCount }} pending · click or drop to add more</p>
            </template>
            </div>
          </div>

          <!-- Model config -->
          <ModelConfig v-model="config" :has-cuda="hasCuda" />

          <!-- III hint -->
          <transition name="tip">
            <div v-if="config.model === 'III' && workspaceView === 'single'" class="scanpath-tip">
              <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
                <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
                <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
              </svg>
              <div>
                <p class="tip-title">Scanpath Mode</p>
                <p class="tip-body">Left-click add · Right-click delete · Drag to adjust</p>
                <span v-if="fixations.length > 0" class="tip-count">{{ fixations.length }} fixation(s)</span>
              </div>
            </div>
          </transition>

          <transition name="tip">
            <div v-if="hasBatchQueue && config.model === 'III'" class="scanpath-tip batch-tip">
              <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
                <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
                <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
              </svg>
              <div>
                <p class="tip-title">Batch + III</p>
                <p class="tip-body">Batch mode uses image center as fixation for each image.</p>
              </div>
            </div>
          </transition>

          <!-- Run -->
          <button class="btn-run" :disabled="!canInfer" @click="runInfer">
            <span v-if="loading || uploading" class="run-spinner"></span>
            <template v-else>
              <svg width="11" height="11" viewBox="0 0 11 11" fill="currentColor"><path d="M2 1.5l7.5 4-7.5 4z"/></svg>
              {{ runButtonLabel }}
            </template>
          </button>

          <UploadStoragePanel ref="storagePanel" :on-log="(t, l) => addLog(t, l)" @refreshed="uploadLimits = $event" />
        </div>
      </aside>

      <section class="workspace">
        <div class="workspace-scroll">
        <template v-if="workspaceView === 'batch' && hasBatchQueue">
          <div class="batch-header">
            <div>
              <p class="batch-title">Batch Results</p>
              <p class="batch-sub">{{ batchUploads.length }} in queue · {{ pendingBatchCount }} pending · DeepGaze{{ config.model }}</p>
            </div>
            <div class="batch-header-actions">
              <p v-if="batchProgressLabel" class="batch-progress">{{ batchProgressLabel }}</p>
              <button
                v-if="pendingBatchCount"
                type="button"
                class="btn-batch-action btn-batch-action--pending"
                @click="cancelAllPending"
              >
                Cancel all pending
              </button>
              <button
                v-if="batchResults.some(r => r.status === 'ok' || r.status === 'error')"
                type="button"
                class="btn-batch-action btn-batch-action--completed"
                @click="clearCompletedBatch"
              >
                Clear completed
              </button>
            </div>
          </div>

          <transition name="tip">
            <div v-if="showBatchHistoryHint" class="batch-history-hint">
              <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
                <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
                <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
              </svg>
              <p class="batch-history-hint-text">
                Click a completed card for full view, or open
                <button type="button" class="batch-history-link" @click="focusHistoryDock">History</button>
                below (newest on the left).
              </p>
            </div>
          </transition>

          <BatchResultsGrid
            :items="batchResults"
            :model="config.model"
            @select="openBatchItemSingle"
            @cancel="cancelBatchItem"
          />
        </template>

        <template v-else-if="imageSrc">
        <div class="tab-row">
          <div class="tab-bar">
            <button :class="{ active: viewTab === 'original' }" @click="viewTab = 'original'">Original</button>
            <button :class="{ active: viewTab === 'saliency' }" :disabled="!saliencySrc" @click="saliencySrc && (viewTab = 'saliency')">Overlay</button>
            <button :class="{ active: viewTab === 'raw' }" :disabled="!saliencyRawSrc" @click="saliencyRawSrc && (viewTab = 'raw')">Raw</button>
            <button
              v-if="hasBatchQueue"
              type="button"
              class="tab-batch-link"
              @click="showBatchView"
            >
              Batch Results
              <span class="tab-batch-count">{{ batchUploads.length }}</span>
            </button>
          </div>
          <div class="tab-actions">
            <button class="btn-icon" :class="{ active: fitView }" :title="fitView ? 'Fit to view (click to fill width)' : 'Fill width (click to fit to view)'" @click="toggleFitView">
              <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                <rect x="2.5" y="2.5" width="10" height="10" rx="1.5" stroke="currentColor" stroke-width="1.2"/>
                <path d="M5 5l-.001 0M10 5h0M5 10h0M10 10h0" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
                <path d="M6 6l3 3M6 9V6h0M6 6h3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
            <button v-if="activeDisplaySrc" class="btn-download" title="Download current view" @click="downloadSaliency">
              <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                <path d="M7.5 2v7.5M4.5 6.5L7.5 9.5l3-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M2.5 11.5v1a1 1 0 001 1h8a1 1 0 001-1v-1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
              </svg>
            </button>
          </div>
        </div>

        <ImageCanvas
          :image-src="imageSrc"
          :saliency-src="activeDisplaySrc"
          :width="displayW" :height="displayH"
          :native-width="imageW" :native-height="imageH"
          :model-name="viewingModel" :fixations="fixations"
          :fit-view="fitView"
          @update:fixations="fixations = $event"
        />
        </template>

        <div v-else class="empty-state">
          <div class="empty-eye">
            <svg width="72" height="72" viewBox="0 0 72 72" fill="none">
              <ellipse cx="36" cy="36" rx="30" ry="18" stroke="currentColor" stroke-width="1.6"/>
              <circle cx="36" cy="36" r="10" stroke="currentColor" stroke-width="1.4"/>
              <circle cx="36" cy="36" r="4" fill="currentColor" opacity="0.6"/>
              <circle cx="38.5" cy="33.5" r="1.5" fill="currentColor" opacity="0.8"/>
            </svg>
          </div>
          <p class="empty-title">Upload image(s) to start analysis</p>
          <p class="empty-body">Drag to the left panel, or select multiple with Ctrl/Shift+click</p>
          <p v-if="history.length" class="empty-body history-hint">
            Or pick a result from the <button type="button" class="empty-history-link" @click="focusHistoryDock">History</button> panel below
          </p>
        </div>

        </div>

        <transition name="fade">
          <div v-if="loading && workspaceView === 'single'" class="loading-veil">
            <div class="loading-orb"></div>
            <p class="loading-label">Analyzing</p>
            <p class="loading-sub">Running model inference, please wait</p>
          </div>
        </transition>
      </section>
    </main>

    <!-- Bottom log dock (VSCode-style, collapsible & resizable) -->
    <BottomDock
      ref="bottomDock"
      :logs="logs"
      :history="history"
      :active-history-id="activeHistoryId"
      @clear-logs="clearLogs"
      @select-history="selectHistory"
      @clear-history="clearHistory"
    />
  </div>
</template>

<style scoped>
.app { display: flex; flex-direction: column; height: 100vh; }

/* ── Topbar ── */
.topbar {
  flex-shrink: 0; height: 52px;
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 22px;
  background: var(--topbar-bg);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-bottom: 1px solid var(--border-faint);
  z-index: 20;
}
.topbar-brand { display: flex; align-items: center; gap: 9px; }
.brand-mark { color: var(--accent-violet); display: flex; align-items: center; }
.brand-name {
  font-family: var(--font-display);
  font-size: 17px; font-weight: 600; letter-spacing: 0.04em;
  color: var(--text-primary);
}
.brand-sep {
  width: 1px; height: 14px;
  background: var(--border-soft); margin: 0 4px;
}
.brand-sub {
  font-size: 10px; color: var(--text-muted);
  letter-spacing: 0.1em; text-transform: uppercase;
}
.topbar-right { display: flex; align-items: center; gap: 10px; }

/* Theme toggle button */
.theme-toggle {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  color: var(--text-secondary);
  transition: all 0.2s ease;
}
.theme-toggle:hover { background: var(--bg-elevated); color: var(--text-primary); border-color: var(--border-soft); }
.theme-toggle svg { overflow: visible; }

.stat-pills { display: flex; align-items: center; gap: 6px; }
.stat-pill {
  display: inline-flex; align-items: center; gap: 5px;
  font-family: var(--font-mono); font-size: 10.5px;
  padding: 3px 9px; border-radius: 20px;
  border: 1px solid var(--border-faint);
  background: var(--bg-surface);
  color: var(--text-secondary);
}
.stat-pill svg { color: var(--text-muted); flex-shrink: 0; }
.stat-num { font-variant-numeric: tabular-nums; letter-spacing: 0.02em; }
.stat-cap {
  font-size: 9px; color: var(--text-muted);
  letter-spacing: 0.06em; text-transform: uppercase;
}
.stat-pill.online { color: var(--accent-teal); border-color: rgba(94,234,212,0.2); }
.stat-live-dot {
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--accent-teal);
  box-shadow: 0 0 4px rgba(94,234,212,0.6);
  animation: pulse-dot 2.5s ease-in-out infinite;
}

.ws-badge {
  display: flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 10.5px;
  padding: 3px 10px; border-radius: 20px;
  border: 1px solid var(--border-faint);
  background: var(--bg-surface);
}
.ws-badge.on { color: var(--accent-teal); border-color: rgba(94,234,212,0.2); }
.ws-badge.off { color: var(--text-muted); }
.ws-dot {
  width: 5px; height: 5px; border-radius: 50%;
  background: currentColor;
}
.ws-badge.on .ws-dot { animation: pulse-dot 2.5s ease-in-out infinite; }
@keyframes pulse-dot {
  0%,100% { box-shadow: 0 0 4px rgba(94,234,212,0.5); }
  50%      { box-shadow: 0 0 10px rgba(94,234,212,1); }
}

/* ── Layout ── */
.layout { flex: 1; min-height: 0; display: grid; grid-template-columns: 290px 1fr; }

/* ── Sidebar ── */
.sidebar {
  min-height: 0; overflow-y: auto;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border-faint);
}
.sidebar-inner { display: flex; flex-direction: column; gap: 9px; padding: 14px 12px 28px; }

/* ── Upload ── */
.upload-zone-wrap {
  position: relative;
}
.batch-info-wrap {
  position: absolute; top: 8px; right: 8px;
  z-index: 4;
  display: inline-flex; align-items: center;
}
.batch-info-btn {
  display: inline-flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; padding: 0;
  border: none; border-radius: 50%;
  background: var(--bg-elevated);
  border: 1px solid var(--border-faint);
  color: var(--text-muted);
  cursor: help; transition: color 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}
.batch-info-btn:hover,
.batch-info-btn:focus-visible,
.batch-info-wrap:focus-within .batch-info-btn {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.28);
  background: rgba(167,139,250,0.08);
  outline: none;
}
.batch-info-tooltip {
  position: absolute; right: 0; top: calc(100% + 6px);
  width: max-content; max-width: 220px;
  padding: 8px 10px; border-radius: var(--radius-sm);
  background: var(--bg-elevated);
  border: 1px solid var(--border-soft);
  box-shadow: var(--shadow-card);
  font-size: 10px; line-height: 1.45;
  color: var(--text-secondary); text-align: left;
  white-space: pre-line;
  pointer-events: none; opacity: 0; visibility: hidden;
  transition: opacity 0.15s ease, visibility 0.15s ease;
  z-index: 5;
}
.batch-info-wrap:hover .batch-info-tooltip,
.batch-info-wrap:focus-within .batch-info-tooltip {
  opacity: 1; visibility: visible;
}

.upload-zone {
  position: relative;
  border: 1px dashed var(--border-soft);
  border-radius: var(--radius-lg);
  padding: 20px 14px;
  cursor: pointer; text-align: center;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 7px;
  min-height: 108px;
  background: var(--bg-surface);
  transition: all 0.3s ease;
  overflow: hidden;
}
.upload-zone::after {
  content: '';
  position: absolute; inset: 0; border-radius: var(--radius-lg);
  background: radial-gradient(ellipse at 50% -20%, rgba(167,139,250,0.08) 0%, transparent 60%);
  opacity: 0; transition: opacity 0.3s;
  pointer-events: none;
  z-index: 0;
}
.upload-zone:hover::after, .upload-zone.over::after { opacity: 1; }
.upload-zone:focus-visible {
  outline: 2px solid var(--accent-violet);
  outline-offset: 2px;
}
.upload-zone:hover, .upload-zone.over {
  border-color: rgba(167,139,250,0.28);
  background: rgba(167,139,250,0.03);
}
.upload-icon-svg { color: var(--text-muted); transition: color 0.3s, transform 0.3s; position: relative; z-index: 1; }
.upload-zone:hover .upload-icon-svg { color: var(--accent-violet); transform: translateY(-2px); }
.up-title { font-size: 12.5px; font-weight: 500; color: var(--text-secondary); position: relative; z-index: 1; }
.up-sub { font-size: 10px; color: var(--text-muted); letter-spacing: 0.05em; position: relative; z-index: 1; }
.upload-preview {
  width: 100%; max-height: 160px; object-fit: contain;
  border-radius: var(--radius-sm); position: relative; z-index: 1;
}
.upload-info { z-index: 1; }
.up-filename { font-size: 11px; color: var(--text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 220px; }
.upload-hover-mask {
  position: absolute; inset: 0; z-index: 2;
  display: flex; align-items: center; justify-content: center;
  background: var(--scrim-strong);
  border-radius: var(--radius-lg);
  font-size: 11.5px; color: var(--text-secondary);
  opacity: 0; transition: opacity 0.2s;
  backdrop-filter: blur(4px);
}
.upload-zone.filled:hover .upload-hover-mask { opacity: 1; }

/* ── Scanpath Tip ── */
.scanpath-tip {
  display: flex; gap: 8px; align-items: flex-start;
  padding: 10px 11px; border-radius: var(--radius-md);
  background: rgba(167,139,250,0.055);
  border: 1px solid rgba(167,139,250,0.14);
  color: var(--accent-violet);
}
.tip-title { font-size: 11px; font-weight: 500; color: var(--text-accent); margin-bottom: 2px; }
.tip-body { font-size: 10.5px; color: var(--text-secondary); }
.tip-count {
  display: inline-block; margin-top: 5px;
  font-size: 10px; font-family: var(--font-mono);
  padding: 1px 8px; border-radius: 10px;
  background: rgba(167,139,250,0.15); color: var(--text-accent);
}
.batch-tip { margin-top: -4px; }

/* ── Run Button ── */
.btn-run {
  position: relative; overflow: hidden;
  width: 100%; padding: 11px 16px;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, #4c3fb0 0%, #7c3aed 60%, #9d72ff 100%);
  border: 1px solid rgba(167,139,250,0.25);
  color: rgba(255,255,255,0.92);
  font-size: 12.5px; font-weight: 500; letter-spacing: 0.06em;
  display: flex; align-items: center; justify-content: center; gap: 8px;
  transition: all 0.25s ease;
}
.btn-run::before {
  content: '';
  position: absolute; inset: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.1), transparent);
  transform: translateX(-100%);
  transition: transform 0.7s ease;
}
.btn-run:hover:not(:disabled)::before { transform: translateX(100%); }
.btn-run:hover:not(:disabled) {
  box-shadow: 0 6px 28px rgba(124,58,237,0.45);
  transform: translateY(-1px);
}
.btn-run:disabled { opacity: 0.3; cursor: not-allowed; background: rgba(255,255,255,0.04); }
.run-spinner {
  width: 13px; height: 13px;
  border: 1.5px solid rgba(255,255,255,0.25);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ── Workspace ── */
.workspace {
  min-height: 0; overflow: hidden;
  display: flex; flex-direction: column;
  position: relative;
}
/* Inner scroll area; the workspace itself stays put so .loading-veil (inset:0)
   always covers the visible viewport and keeps its text centered, even when a
   tall image scrolls. */
.workspace-scroll {
  flex: 1; min-height: 0; overflow-y: auto;
  display: flex; flex-direction: column;
  padding: 18px 20px;
}

.batch-header {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
  margin-bottom: 14px; flex-shrink: 0;
}
.batch-header-actions {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px;
}
.btn-batch-action {
  font-size: 10px; padding: 4px 10px; border-radius: var(--radius-sm);
  background: var(--bg-surface); border: 1px solid var(--border-faint);
  color: var(--text-muted); cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body); white-space: nowrap;
}
.btn-batch-action--pending {
  color: var(--accent-rose);
  border-color: rgba(244,63,94,0.28);
  background: rgba(244,63,94,0.08);
}
.btn-batch-action--pending:hover {
  color: #fb7185;
  border-color: rgba(244,63,94,0.42);
  background: rgba(244,63,94,0.14);
}
.btn-batch-action--completed {
  color: var(--accent-teal);
  border-color: rgba(94,234,212,0.28);
  background: rgba(94,234,212,0.08);
}
.btn-batch-action--completed:hover {
  color: #5eead4;
  border-color: rgba(94,234,212,0.42);
  background: rgba(94,234,212,0.14);
}
.tab-batch-link {
  display: inline-flex; align-items: center; gap: 6px;
  margin-left: 6px; padding: 4px 10px;
  border-radius: var(--radius-sm);
  background: rgba(124,58,237,0.1);
  border: 1px solid rgba(124,58,237,0.22);
  color: var(--text-accent);
  font-size: 11px; font-weight: 500; cursor: pointer;
  transition: all 0.2s ease;
}
.tab-batch-link:hover {
  background: rgba(124,58,237,0.16);
  border-color: rgba(124,58,237,0.32);
}
.tab-batch-count {
  font-family: var(--font-mono); font-size: 9px;
  padding: 1px 5px; border-radius: 8px;
  background: rgba(255,255,255,0.06); color: var(--text-secondary);
}
.batch-title {
  font-family: var(--font-display);
  font-size: 18px; font-weight: 400; letter-spacing: 0.04em;
  color: var(--text-primary);
}
.batch-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
.batch-progress {
  font-family: var(--font-mono); font-size: 11px;
  color: var(--text-accent);
}
.batch-history-hint {
  display: flex; gap: 8px; align-items: flex-start;
  margin-bottom: 12px; padding: 10px 12px;
  border-radius: var(--radius-md);
  background: rgba(94,234,212,0.06);
  border: 1px solid rgba(94,234,212,0.18);
  color: var(--accent-teal);
  flex-shrink: 0;
}
.batch-history-hint-text {
  font-size: 11px; line-height: 1.45; color: var(--text-secondary);
}
.batch-history-link,
.empty-history-link {
  display: inline; padding: 0; margin: 0;
  background: none; border: none;
  color: var(--text-accent); font: inherit;
  text-decoration: underline; text-underline-offset: 2px;
  cursor: pointer;
}
.batch-history-link:hover,
.empty-history-link:hover { color: var(--accent-violet); }

.tab-row {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 14px; flex-shrink: 0;
}
.tab-bar {
  display: flex; gap: 1px;
  background: var(--bg-surface);
  border-radius: var(--radius-sm);
  padding: 3px; width: fit-content;
  border: 1px solid var(--border-faint);
}
.tab-actions { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.btn-download, .btn-icon {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  color: var(--text-secondary);
  transition: all 0.2s ease;
}
.btn-download:hover, .btn-icon:hover {
  background: var(--bg-elevated); color: var(--accent-violet);
  border-color: rgba(167,139,250,0.28);
}
.btn-icon.active {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.4);
  background: rgba(167,139,250,0.1);
}
.tab-bar button {
  font-size: 11.5px; padding: 4px 14px;
  border-radius: 5px; border: none;
  background: transparent;
  color: var(--text-muted);
  transition: all 0.2s ease; letter-spacing: 0.03em;
}
.tab-bar button.active { background: var(--bg-elevated); color: var(--text-primary); font-weight: 500; }
.tab-bar button:disabled { opacity: 0.25; cursor: not-allowed; }

/* Empty state */
.empty-state {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 14px;
}
.empty-eye {
  color: var(--accent-violet);
  opacity: 0.55;
  animation: float 5s ease-in-out infinite;
  filter: drop-shadow(0 0 12px rgba(124, 58, 237, 0.35));
}
@keyframes float { 0%,100%{ transform: translateY(0); } 50%{ transform: translateY(-10px); } }
.empty-title {
  font-family: var(--font-display);
  font-size: 22px; font-weight: 300; letter-spacing: 0.04em;
  color: var(--text-secondary);
}
.empty-body { font-size: 11px; color: var(--text-muted); letter-spacing: 0.05em; opacity: 0.8; }
.history-hint { color: var(--text-accent); opacity: 0.85; }

/* Loading veil */
.loading-veil {
  position: absolute; inset: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px;
  background: var(--scrim);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}
.loading-orb {
  width: 48px; height: 48px; border-radius: 50%;
  border: 1px solid var(--border-soft);
  border-top-color: var(--accent-violet);
  box-shadow: 0 0 20px rgba(124,58,237,0.2);
  animation: spin 1.1s linear infinite;
}
.loading-label {
  font-family: var(--font-display);
  font-size: 22px; font-weight: 300; letter-spacing: 0.12em;
  color: var(--text-secondary);
}
.loading-sub { font-size: 11px; color: var(--text-muted); }

/* Transitions */
.tip-enter-active { transition: all 0.3s ease; }
.tip-leave-active { transition: all 0.2s ease; }
.tip-enter-from, .tip-leave-to { opacity: 0; transform: translateY(-5px); }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

/* icon-swap transition */
.icon-swap-enter-active, .icon-swap-leave-active { transition: all 0.2s ease; }
.icon-swap-enter-from { opacity: 0; transform: rotate(-30deg) scale(0.8); }
.icon-swap-leave-to   { opacity: 0; transform: rotate(30deg) scale(0.8); }
</style>
