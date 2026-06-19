import { ref, onUnmounted } from 'vue'
import type { LogEntry } from '../components/LogViewer.vue'

export function useLogSocket(url: string) {
  const logs = ref<LogEntry[]>([])
  const connected = ref(false)
  let ws: WebSocket | null = null
  let retryTimer: ReturnType<typeof setTimeout> | null = null

  function now() {
    return new Date().toLocaleTimeString('zh-TW', { hour12: false })
  }

  function addLog(text: string, level: LogEntry['level'] = 'info') {
    logs.value.push({ time: now(), level, text })
  }

  function connect() {
    ws = new WebSocket(url)
    ws.onopen = () => { connected.value = true }
    ws.onclose = () => {
      connected.value = false
      retryTimer = setTimeout(connect, 3000)
    }
    ws.onerror = () => { ws?.close() }
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'log') addLog(msg.text, msg.level ?? 'info')
      } catch { /* ignore */ }
    }
  }

  function clearLogs() { logs.value = [] }

  connect()

  onUnmounted(() => {
    if (retryTimer) clearTimeout(retryTimer)
    ws?.close()
  })

  return { logs, connected, addLog, clearLogs }
}
