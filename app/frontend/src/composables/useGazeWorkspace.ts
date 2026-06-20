import { ref, computed, type Ref } from 'vue'
import type { Fixation } from '../components/ImageCanvas.vue'
import type { ModelConfig as ModelConfigType } from '../components/ModelConfig.vue'
import type { BatchResultItem } from '../components/BatchResultsGrid.vue'
import type { InferHistoryItem } from '../components/InferenceHistory.vue'
import type { BatchProgress, UploadsChanged } from './useLogSocket'
import {
  uploadImage,
  runBatchInference,
  deleteUpload,
  getErrorMessage,
  type BatchInferResultItem,
} from '../api/deepgaze'

type LogLevel = 'info' | 'warn' | 'error'

interface UploadedImage {
  file_id: string
  filename: string
  preview: string
  width: number
  height: number
}

export interface GazeWorkspaceOptions {
  /** Live model configuration (model / device / resize / ...). */
  config: Ref<ModelConfigType>
  /** Append a line to the shared log dock. */
  addLog: (text: string, level?: LogLevel) => void
  limits: {
    loadUploadLimits: () => Promise<void>
    validateFiles: (files: File[], queueCount: number) => string | null
  }
  hooks: {
    /** Refresh the storage panel after an upload/cancel/cleanup. */
    refreshStorage: () => void
    /** Focus the history tab in the bottom dock after a batch completes. */
    focusHistory: () => void
  }
}

const HISTORY_MAX = 30

/**
 * Core analysis state machine: single-image view, batch queue, inference
 * history, upload handling, running inference and downloads. These concerns
 * share the central single-view display state (both batch selection and history
 * write into it), so they live together here rather than in separate composables.
 */
export function useGazeWorkspace(opts: GazeWorkspaceOptions) {
  const { config, addLog, limits, hooks } = opts

  // ── Single-image display state ──
  const fileId = ref(''); const imageSrc = ref(''); const imageW = ref(0); const imageH = ref(0); const imageFilename = ref('')
  const saliencySrc = ref(''); const saliencyRawSrc = ref(''); const inferredW = ref(0); const inferredH = ref(0)
  const fixations = ref<Fixation[]>([])
  const loading = ref(false); const uploading = ref(false)
  const viewTab = ref<'original' | 'saliency' | 'raw'>('original')

  // Model of the currently displayed result (set whenever a result is shown).
  const resultModel = ref<string>(config.value.model)
  // Model the canvas should reflect. On the Original tab the user is composing or
  // re-editing, so follow the live config.model (this lets III fixation editing
  // turn on when they switch to III). When viewing a result (Overlay/Raw) reflect
  // the model that produced it, so the read-only fixation overlay stays correct.
  const viewingModel = computed(() =>
    viewTab.value === 'original' ? config.value.model : resultModel.value,
  )

  // Image sizing: "fit to view" scales the image to the visible area; otherwise
  // it fills width and the workspace scrolls. Persisted across sessions.
  const fitView = ref(localStorage.getItem('dg-fit-view') !== '0')
  function toggleFitView() {
    fitView.value = !fitView.value
    localStorage.setItem('dg-fit-view', fitView.value ? '1' : '0')
  }

  // ── Batch queue state ──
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

  // ── History ──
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

  function resetSingleState() {
    fileId.value = ''; imageSrc.value = ''; imageW.value = 0; imageH.value = 0; imageFilename.value = ''
    saliencySrc.value = ''; saliencyRawSrc.value = ''; inferredW.value = 0; inferredH.value = 0
    fixations.value = []; viewTab.value = 'original'
    resultModel.value = config.value.model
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
    resultModel.value = config.value.model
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
    resultModel.value = item.model
    viewTab.value = item.saliency ? 'saliency' : 'original'
  }

  function clearHistory() {
    history.value = []
    activeHistoryId.value = null
  }

  function applyBatchProgress(targetFileId: string, status: BatchResultItem['status'], error?: string) {
    const idx = batchResults.value.findIndex(r => r.file_id === targetFileId)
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

  function handleBatchProgress(p: BatchProgress) {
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
  }

  // The upload dir is shared across sessions; when any client cleans/deletes/uploads,
  // refresh storage everywhere and surface a log for destructive cleanups.
  function handleUploadsChanged(p: UploadsChanged) {
    limits.loadUploadLimits()
    hooks.refreshStorage()
    if (p.reason === 'cleanup') {
      if (p.deleted_count && p.deleted_count > 0) {
        const freedMb = ((p.freed_bytes ?? 0) / (1024 * 1024)).toFixed(1)
        addLog(`[Storage] Uploads cleaned: removed ${p.deleted_count} file(s), freed ${freedMb} MB · ${p.file_count} remaining`)
      } else {
        addLog(`[Storage] Cleanup ran: no files removed · ${p.file_count} remaining`, 'warn')
      }
    }
  }

  async function handleFiles(raw: FileList | File[]) {
    const files = Array.from(raw).filter(f => f.type.startsWith('image/'))
    if (!files.length) return

    await limits.loadUploadLimits()
    const validationError = limits.validateFiles(files, batchResults.value.length)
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
      await limits.loadUploadLimits()
      hooks.refreshStorage()
    } catch (e: unknown) {
      addLog(`[Error] Upload failed: ${getErrorMessage(e)}`, 'error')
    } finally {
      uploading.value = false
    }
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
      if (data.completed > 0) hooks.focusHistory()
    } catch (e: unknown) {
      addLog(`[Error] ${getErrorMessage(e)}`, 'error')
    } finally {
      loading.value = false
    }
  }

  async function cancelBatchItem(targetFileId: string) {
    const item = batchResults.value.find(r => r.file_id === targetFileId)
    if (!item || item.status !== 'pending') return
    try {
      await deleteUpload(targetFileId)
      removeBatchItemLocal(targetFileId)
      addLog(`[Cancel] Removed ${item.filename} from queue`)
      await limits.loadUploadLimits()
      hooks.refreshStorage()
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
    await limits.loadUploadLimits()
    hooks.refreshStorage()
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

  return {
    // single-view state
    fileId, imageSrc, imageW, imageH, imageFilename,
    saliencySrc, saliencyRawSrc, inferredW, inferredH,
    fixations, loading, uploading, viewTab, resultModel,
    viewingModel, fitView, toggleFitView,
    displayW, displayH, activeDisplaySrc,
    // batch state
    batchUploads, batchResults, workspaceView,
    hasBatchQueue, pendingBatchCount, hasPendingBatch, runButtonLabel,
    batchProgressLabel, showBatchHistoryHint,
    // history
    history, activeHistoryId,
    canInfer,
    // actions
    showBatchView, openBatchItemSingle,
    selectHistory, clearHistory,
    handleFiles, runInfer,
    cancelBatchItem, cancelAllPending, clearCompletedBatch,
    downloadSaliency,
    // socket handlers
    handleBatchProgress, handleUploadsChanged,
  }
}
