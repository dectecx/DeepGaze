import { ref, onUnmounted } from 'vue'
import type { LogEntry } from '../components/BottomDock.vue'

export interface BatchProgress {
  current: number
  total: number
  file_id: string
  status: 'running' | 'done' | 'error'
  error?: string
  saliency?: string
  original?: string
  saliency_raw?: string
  width?: number
  height?: number
}

export interface UploadsChanged {
  reason: 'cleanup' | 'delete' | 'upload'
  file_count: number
  total_bytes: number
  deleted_count?: number
  freed_bytes?: number
}

export interface StatsPayload {
  online: number
  total_visits: number
  total_analyses: number
}

const MAX_LOGS = 500

export function useLogSocket(url: string) {
  const logs = ref<LogEntry[]>([])
  const connected = ref(false)
  let ws: WebSocket | null = null
  let retryTimer: ReturnType<typeof setTimeout> | null = null
  let batchProgressHandler: ((p: BatchProgress) => void) | null = null
  let uploadsChangedHandler: ((p: UploadsChanged) => void) | null = null
  let statsHandler: ((s: StatsPayload) => void) | null = null

  // Exponential backoff for reconnects: 1s → 2s → ... capped at 30s.
  // No hard retry cap so the stream auto-recovers whenever the backend returns.
  const RECONNECT_BASE_MS = 1000
  const RECONNECT_MAX_MS = 30000
  let reconnectDelay = RECONNECT_BASE_MS

  function now() {
    return new Date().toLocaleTimeString(undefined, { hour12: false })
  }

  function addLog(text: string, level: LogEntry['level'] = 'info') {
    logs.value.push({ time: now(), level, text })
    if (logs.value.length > MAX_LOGS) logs.value.shift()
  }

  function onBatchProgress(handler: (p: BatchProgress) => void) {
    batchProgressHandler = handler
  }

  function onUploadsChanged(handler: (p: UploadsChanged) => void) {
    uploadsChangedHandler = handler
  }

  function onStats(handler: (s: StatsPayload) => void) {
    statsHandler = handler
  }

  function connect() {
    ws = new WebSocket(url)
    ws.onopen = () => {
      connected.value = true
      reconnectDelay = RECONNECT_BASE_MS  // reset backoff after a successful connection
    }
    ws.onclose = () => {
      connected.value = false
      retryTimer = setTimeout(connect, reconnectDelay)
      reconnectDelay = Math.min(reconnectDelay * 2, RECONNECT_MAX_MS)
    }
    ws.onerror = () => { ws?.close() }
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'log') addLog(msg.text, msg.level ?? 'info')
        else if (msg.type === 'batch_progress') {
          batchProgressHandler?.({
            current: msg.current,
            total: msg.total,
            file_id: msg.file_id,
            status: msg.status,
            error: msg.error,
            saliency: msg.saliency,
            original: msg.original,
            saliency_raw: msg.saliency_raw,
            width: msg.width,
            height: msg.height,
          })
        }
        else if (msg.type === 'uploads_changed') {
          uploadsChangedHandler?.({
            reason: msg.reason,
            file_count: msg.file_count,
            total_bytes: msg.total_bytes,
            deleted_count: msg.deleted_count,
            freed_bytes: msg.freed_bytes,
          })
        }
        else if (msg.type === 'stats') {
          statsHandler?.({
            online: msg.online,
            total_visits: msg.total_visits,
            total_analyses: msg.total_analyses,
          })
        }
      } catch { /* ignore */ }
    }
  }

  function clearLogs() { logs.value = [] }

  connect()

  onUnmounted(() => {
    if (retryTimer) clearTimeout(retryTimer)
    ws?.close()
  })

  return { logs, connected, addLog, clearLogs, onBatchProgress, onUploadsChanged, onStats }
}
