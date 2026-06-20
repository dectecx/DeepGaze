<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { useResizablePanel } from '../composables/useResizablePanel'

export interface LogEntry {
  time: string
  level: 'info' | 'error' | 'warn'
  text: string
}

const props = defineProps<{ logs: LogEntry[] }>()
const emit = defineEmits<{ clear: [] }>()

const { collapsed, height, startDrag, toggle } = useResizablePanel({
  storageKey: 'dg-log',
  defaultHeight: 200,
  minHeight: 90,
  maxHeightRatio: 0.7,
})

const listEl = ref<HTMLElement | null>(null)
const autoScroll = ref(true)

watch(() => props.logs.length, async () => {
  if (!autoScroll.value || collapsed.value) return
  await nextTick()
  listEl.value?.scrollTo({ top: listEl.value.scrollHeight, behavior: 'smooth' })
})
function onScroll() {
  if (!listEl.value) return
  const { scrollTop, scrollHeight, clientHeight } = listEl.value
  autoScroll.value = scrollHeight - scrollTop - clientHeight < 40
}
</script>

<template>
  <div class="log-dock" :class="{ collapsed }" :style="collapsed ? undefined : { height: `${height}px` }">
    <div v-if="!collapsed" class="resize-handle" @mousedown="startDrag" title="Drag to resize"></div>

    <div class="log-header" @click="toggle" :title="collapsed ? 'Expand log' : 'Collapse log'">
      <div class="log-header-left">
        <svg class="log-chevron" :class="{ collapsed }" width="11" height="11" viewBox="0 0 11 11" fill="none">
          <path d="M2.5 4l3 3 3-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div class="log-indicator" :class="{ active: logs.length > 0 }"></div>
        <span class="log-title">LOG</span>
        <span class="log-count">{{ logs.length }}</span>
        <span class="log-hint">{{ collapsed ? 'click to expand' : 'click to collapse' }}</span>
      </div>
      <div class="log-controls">
        <label class="autoscroll-toggle" title="Auto-scroll to latest log" @click.stop>
          <span class="autoscroll-label">Auto-scroll</span>
          <input type="checkbox" v-model="autoScroll" />
          <span class="toggle-track"><span class="toggle-thumb"></span></span>
        </label>
        <button class="btn-clear" @click.stop="emit('clear')" title="Clear log">
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
            <path d="M2 2l7 7M9 2L2 9" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
          </svg>
        </button>
      </div>
    </div>

    <div v-show="!collapsed" ref="listEl" class="log-list" @scroll="onScroll">
      <p v-if="logs.length === 0" class="log-empty">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" style="opacity:0.3">
          <rect x="3" y="5" width="14" height="2" rx="1" fill="currentColor"/>
          <rect x="3" y="9" width="10" height="2" rx="1" fill="currentColor"/>
          <rect x="3" y="13" width="7" height="2" rx="1" fill="currentColor"/>
        </svg>
        Waiting to run...
      </p>
      <div v-for="(log, i) in logs" :key="i" class="log-row" :class="log.level">
        <span class="log-time">{{ log.time }}</span>
        <span class="log-text">{{ log.text }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.log-dock {
  position: relative;
  flex-shrink: 0;
  background: var(--bg-panel);
  border-top: 1px solid var(--border-faint);
  display: flex; flex-direction: column;
  overflow: hidden;
  max-height: 70vh;
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  box-shadow: 0 -4px 16px rgba(0,0,0,0.18);
}
.log-dock.collapsed { height: auto; }

/* Top-edge drag handle */
.resize-handle {
  position: absolute; top: 0; left: 0; right: 0; height: 6px;
  cursor: ns-resize; z-index: 5;
}
.resize-handle::after {
  content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: transparent; transition: background 0.2s;
}
.resize-handle:hover::after { background: var(--accent-violet); }

.log-header {
  flex-shrink: 0;
  display: flex; align-items: center; justify-content: space-between;
  padding: 6px 14px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-faint);
  cursor: pointer; user-select: none;
}
.log-header:hover { background: var(--bg-elevated); }
.log-dock.collapsed .log-header { border-bottom: none; }
.log-header-left { display: flex; align-items: center; gap: 7px; }
.log-hint {
  font-size: 9.5px; letter-spacing: 0.04em;
  color: var(--text-muted); opacity: 0.6;
  margin-left: 2px;
}
.log-header:hover .log-hint { opacity: 0.85; }
.log-chevron { color: var(--text-muted); transition: transform 0.2s ease; }
.log-chevron.collapsed { transform: rotate(-90deg); }
.log-indicator {
  width: 5px; height: 5px; border-radius: 50%;
  background: var(--text-muted);
  transition: all 0.4s;
}
.log-indicator.active {
  background: var(--accent-teal);
  box-shadow: 0 0 6px rgba(94,234,212,0.6);
  animation: pulse-log 3s ease-in-out infinite;
}
@keyframes pulse-log {
  0%,100% { box-shadow: 0 0 4px rgba(94,234,212,0.4); }
  50%      { box-shadow: 0 0 10px rgba(94,234,212,0.8); }
}
.log-title {
  font-family: var(--font-mono);
  font-size: 9.5px; font-weight: 500; letter-spacing: 0.12em;
  color: var(--text-muted);
}
.log-count {
  font-family: var(--font-mono);
  font-size: 9px; padding: 1px 5px;
  background: rgba(255,255,255,0.05);
  border-radius: 8px; color: var(--text-muted);
}

.log-controls { display: flex; align-items: center; gap: 8px; }

/* Auto-scroll toggle */
.autoscroll-toggle { cursor: pointer; display: flex; align-items: center; gap: 6px; }
.autoscroll-label {
  font-size: 9.5px; letter-spacing: 0.04em;
  color: var(--text-muted); user-select: none;
}
.autoscroll-toggle:hover .autoscroll-label { color: var(--text-secondary); }
.autoscroll-toggle input { display: none; }
.toggle-track {
  width: 26px; height: 13px; border-radius: 7px;
  background: rgba(255,255,255,0.06);
  border: 1px solid var(--border-faint);
  display: flex; align-items: center; padding: 1px;
  transition: all 0.25s ease;
}
.autoscroll-toggle input:checked + .toggle-track {
  background: rgba(167,139,250,0.2);
  border-color: rgba(167,139,250,0.3);
}
.toggle-thumb {
  width: 9px; height: 9px; border-radius: 50%;
  background: var(--text-muted);
  transition: all 0.25s ease;
}
.autoscroll-toggle input:checked + .toggle-track .toggle-thumb {
  transform: translateX(13px);
  background: var(--accent-violet);
}

.btn-clear {
  display: flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; border-radius: 5px;
  background: rgba(255,255,255,0.04); border: 1px solid var(--border-faint);
  color: var(--text-muted); cursor: pointer; transition: all 0.2s;
}
.btn-clear:hover { background: rgba(251,113,133,0.1); border-color: rgba(251,113,133,0.2); color: var(--accent-rose); }

/* Log list */
.log-list {
  flex: 1; min-height: 0;
  overflow-y: auto; padding: 6px 8px;
  font-family: var(--font-mono); font-size: 10.5px;
  line-height: 1.5;
}
.log-empty {
  color: var(--text-muted); text-align: center;
  padding: 18px 10px; font-family: var(--font-mono);
  font-size: 10px; letter-spacing: 0.06em;
  display: flex; flex-direction: column; align-items: center; gap: 6px;
}
.log-row {
  display: flex; gap: 8px; padding: 2px 10px;
  border-radius: 3px; transition: background 0.15s;
}
.log-row:hover { background: var(--bg-surface); }
.log-time { color: var(--text-muted); flex-shrink: 0; user-select: none; font-size: 9.5px; opacity: 0.6; }
.log-text { white-space: pre-wrap; word-break: break-all; }

.log-row.info  .log-text { color: rgba(147, 197, 253, 0.9); }
.log-row.warn  .log-text { color: rgba(252, 211, 77,  0.9); }
.log-row.error .log-text { color: rgba(252, 165, 165, 0.9); }

/* Light mode needs darker, higher-contrast text on the light background. */
:global(html.light) .log-row.info  .log-text { color: #1e3a8a; font-weight: 500; }
:global(html.light) .log-row.warn  .log-text { color: #b45309; }
:global(html.light) .log-row.error .log-text { color: #be123c; }
:global(html.light) .log-time { opacity: 0.85; }
</style>
