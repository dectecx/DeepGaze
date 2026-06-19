<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'

export interface LogEntry {
  time: string
  level: 'info' | 'error' | 'warn'
  text: string
}

const props = defineProps<{ logs: LogEntry[] }>()
const emit = defineEmits<{ clear: [] }>()

const listEl = ref<HTMLElement | null>(null)
const autoScroll = ref(true)

watch(
  () => props.logs.length,
  async () => {
    if (!autoScroll.value) return
    await nextTick()
    listEl.value?.scrollTo({ top: listEl.value.scrollHeight, behavior: 'smooth' })
  }
)

function onScroll() {
  if (!listEl.value) return
  const { scrollTop, scrollHeight, clientHeight } = listEl.value
  autoScroll.value = scrollHeight - scrollTop - clientHeight < 40
}

const LEVEL_COLOR: Record<string, string> = {
  info:  '#7dd3fc',
  warn:  '#fbbf24',
  error: '#f87171',
}
</script>

<template>
  <div class="log-card">
    <div class="log-header">
      <span class="section-title">執行 Log</span>
      <div class="log-controls">
        <label class="auto-scroll-label">
          <input type="checkbox" v-model="autoScroll" />
          自動捲動
        </label>
        <button class="btn-clear-log" @click="emit('clear')">清除</button>
      </div>
    </div>

    <div ref="listEl" class="log-list" @scroll="onScroll">
      <p v-if="logs.length === 0" class="log-empty">等待執行...</p>
      <div v-for="(log, i) in logs" :key="i" class="log-row">
        <span class="log-time">{{ log.time }}</span>
        <span class="log-text" :style="{ color: LEVEL_COLOR[log.level] ?? '#c0c0d8' }">
          {{ log.text }}
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.log-card {
  background: #0d0d14;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid #2a2a3a;
  display: flex;
  flex-direction: column;
}
.log-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: #151520;
  border-bottom: 1px solid #2a2a3a;
}
.section-title {
  font-size: 12px;
  font-weight: 700;
  color: #6060a0;
  text-transform: uppercase;
  letter-spacing: .06em;
}
.log-controls { display: flex; gap: 10px; align-items: center; }
.auto-scroll-label {
  font-size: 11px; color: #6060a0; cursor: pointer;
  display: flex; align-items: center; gap: 4px;
}
.btn-clear-log {
  font-size: 11px; padding: 2px 8px; border-radius: 4px;
  background: #2a2a3a; border: 1px solid #3a3a5a; color: #808090; cursor: pointer;
}
.btn-clear-log:hover { background: #333350; color: #c0c0d0; }

.log-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px 4px;
  font-family: 'Cascadia Code', 'Consolas', monospace;
  font-size: 12px;
  min-height: 140px;
  max-height: 260px;
}
.log-list::-webkit-scrollbar { width: 4px; }
.log-list::-webkit-scrollbar-thumb { background: #3a3a5a; border-radius: 2px; }

.log-empty { color: #3a3a5a; text-align: center; padding: 20px; font-size: 12px; }
.log-row { display: flex; gap: 8px; padding: 1.5px 10px; }
.log-row:hover { background: rgba(255,255,255,0.03); }
.log-time { color: #3a3a5a; flex-shrink: 0; user-select: none; }
.log-text { color: #7dd3fc; white-space: pre-wrap; word-break: break-all; }
</style>
