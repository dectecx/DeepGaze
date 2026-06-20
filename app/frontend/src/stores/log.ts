import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { LogEntry } from '../components/BottomDock.vue'
import { useWorkspaceStore } from './workspace'
import { useStatsStore } from './stats'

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

const MAX_LOGS = 500
const RECONNECT_BASE_MS = 1000
const RECONNECT_MAX_MS = 30000

/**
 * Real-time log stream + WebSocket connection. `connect()` opens a single
 * app-lifetime socket and dispatches incoming messages to the relevant stores
 * (logs here, batch progress / uploads to the workspace store, stats to the
 * stats store). Reconnects with capped exponential backoff.
 */
export const useLogStore = defineStore('log', () => {
  const logs = ref<LogEntry[]>([])
  const connected = ref(false)

  let ws: WebSocket | null = null
  let retryTimer: ReturnType<typeof setTimeout> | null = null
  let reconnectDelay = RECONNECT_BASE_MS

  function now() {
    return new Date().toLocaleTimeString(undefined, { hour12: false })
  }

  function addLog(text: string, level: LogEntry['level'] = 'info') {
    logs.value.push({ time: now(), level, text })
    if (logs.value.length > MAX_LOGS) logs.value.shift()
  }

  function clearLogs() {
    logs.value = []
  }

  function connect() {
    if (ws) return
    const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/log`
    ws = new WebSocket(url)
    ws.onopen = () => {
      connected.value = true
      reconnectDelay = RECONNECT_BASE_MS  // reset backoff after a successful connection
    }
    ws.onclose = () => {
      connected.value = false
      ws = null
      retryTimer = setTimeout(connect, reconnectDelay)
      reconnectDelay = Math.min(reconnectDelay * 2, RECONNECT_MAX_MS)
    }
    ws.onerror = () => { ws?.close() }
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'log') addLog(msg.text, msg.level ?? 'info')
        else if (msg.type === 'batch_progress') {
          useWorkspaceStore().handleBatchProgress({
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
          useWorkspaceStore().handleUploadsChanged({
            reason: msg.reason,
            file_count: msg.file_count,
            total_bytes: msg.total_bytes,
            deleted_count: msg.deleted_count,
            freed_bytes: msg.freed_bytes,
          })
        }
        else if (msg.type === 'stats') {
          useStatsStore().setStats({
            online: msg.online,
            total_visits: msg.total_visits,
            total_analyses: msg.total_analyses,
          })
        }
      } catch { /* ignore */ }
    }
  }

  function disconnect() {
    if (retryTimer) clearTimeout(retryTimer)
    retryTimer = null
    ws?.close()
    ws = null
  }

  return { logs, connected, addLog, clearLogs, connect, disconnect }
})
