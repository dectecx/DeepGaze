<script setup lang="ts">
import { ref, watch, nextTick, computed } from 'vue'
import { useResizablePanel } from '../composables/useResizablePanel'
import InferenceHistory from './InferenceHistory.vue'
import type { InferHistoryItem } from './InferenceHistory.vue'

export interface LogEntry {
  time: string
  level: 'info' | 'error' | 'warn'
  text: string
}

export type DockTab = 'log' | 'history'

const props = defineProps<{
  logs: LogEntry[]
  history: InferHistoryItem[]
  activeHistoryId: string | null
}>()

const emit = defineEmits<{
  clearLogs: []
  selectHistory: [id: string]
  clearHistory: []
}>()

const TAB_KEY = 'dg-dock-tab'

function loadTab(): DockTab {
  try {
    const saved = localStorage.getItem(TAB_KEY)
    if (saved === 'history' || saved === 'log') return saved
  } catch { /* localStorage unavailable */ }
  return 'log'
}

const activeTab = ref<DockTab>(loadTab())

const { collapsed, height, startDrag, toggle, resizeBy, minHeight, maxHeight } = useResizablePanel({
  storageKey: 'dg-dock',
  defaultHeight: 200,
  minHeight: 90,
  maxHeightRatio: 0.7,
})

const RESIZE_STEP = 24

function onResizeKey(e: KeyboardEvent) {
  switch (e.key) {
    case 'ArrowUp':
      resizeBy(RESIZE_STEP)
      break
    case 'ArrowDown':
      resizeBy(-RESIZE_STEP)
      break
    case 'Home':
      resizeBy(maxHeight.value)
      break
    case 'End':
      resizeBy(-maxHeight.value)
      break
    default:
      return
  }
  e.preventDefault()
}

const listEl = ref<HTMLElement | null>(null)
const autoScroll = ref(true)
const unseenErrors = ref(0)
const unseenWarns = ref(0)

const contentHeight = computed(() => (collapsed.value ? 0 : Math.max(0, height.value - 36)))

const hasUnseenAlerts = computed(() => unseenErrors.value > 0 || unseenWarns.value > 0)
const unseenWarnOnly = computed(() => hasUnseenAlerts.value && unseenErrors.value === 0)

const alertBadge = computed(() => {
  if (unseenErrors.value > 0) {
    return { level: 'error' as const, count: unseenErrors.value }
  }
  if (unseenWarns.value > 0) {
    return { level: 'warn' as const, count: unseenWarns.value }
  }
  return null
})

function isLogInView() {
  return activeTab.value === 'log' && !collapsed.value && autoScroll.value
}

function markAlertsSeen() {
  unseenErrors.value = 0
  unseenWarns.value = 0
}

function notifyAlert(level: 'warn' | 'error') {
  if (isLogInView()) return
  if (level === 'error') unseenErrors.value++
  else unseenWarns.value++
  if (collapsed.value) toggle()
}

async function scrollLogToBottom() {
  if (!autoScroll.value || collapsed.value || activeTab.value !== 'log') return
  await nextTick()
  const el = listEl.value
  if (!el) return
  // Wait for layout (wrapped lines, panel height) before snapping to the true bottom.
  requestAnimationFrame(() => {
    el.scrollTop = el.scrollHeight
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight
    })
  })
}

watch(() => props.logs.length, (len, oldLen = 0) => {
  if (len === 0) {
    markAlertsSeen()
    return
  }
  if (len > oldLen) {
    const last = props.logs[len - 1]
    if (last?.level === 'error' || last?.level === 'warn') {
      notifyAlert(last.level)
    }
  }
  scrollLogToBottom()
})

watch(activeTab, (tab) => {
  if (tab === 'log') {
    markAlertsSeen()
    scrollLogToBottom()
  }
})

function onLogScroll() {
  if (!listEl.value) return
  const { scrollTop, scrollHeight, clientHeight } = listEl.value
  autoScroll.value = scrollHeight - scrollTop - clientHeight < 40
  if (autoScroll.value && activeTab.value === 'log' && !collapsed.value) {
    markAlertsSeen()
  }
}

function setTab(tab: DockTab) {
  activeTab.value = tab
  try { localStorage.setItem(TAB_KEY, tab) } catch { /* ignore */ }
  if (tab === 'log') markAlertsSeen()
  if (collapsed.value) toggle()
}

function onTabClick(tab: DockTab, e: MouseEvent) {
  e.stopPropagation()
  setTab(tab)
}

function focusTab(tab: DockTab) {
  setTab(tab)
}

defineExpose({ focusTab })
</script>

<template>
  <div class="bottom-dock" :class="{ collapsed }" :style="collapsed ? undefined : { height: `${height}px` }">
    <div
      v-if="!collapsed"
      class="resize-handle"
      role="separator"
      aria-orientation="horizontal"
      :aria-valuenow="Math.round(height)"
      :aria-valuemin="minHeight"
      :aria-valuemax="maxHeight"
      tabindex="0"
      aria-label="Resize panel (use arrow keys; Home/End for max/min)"
      title="Drag or use arrow keys to resize"
      @mousedown="startDrag"
      @keydown="onResizeKey"
    ></div>

    <div class="dock-header">
      <button
        type="button"
        class="dock-collapse"
        :title="collapsed ? 'Expand panel' : 'Collapse panel'"
        @click="toggle"
      >
        <svg class="dock-chevron" :class="{ collapsed }" width="11" height="11" viewBox="0 0 11 11" fill="none">
          <path d="M2.5 4l3 3 3-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>

      <div class="dock-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          class="dock-tab"
          :class="{
            active: activeTab === 'log',
            'has-unseen-alerts': hasUnseenAlerts,
            'unseen-warn-only': unseenWarnOnly,
          }"
          :aria-selected="activeTab === 'log'"
          @click="onTabClick('log', $event)"
        >
          <span class="dock-tab-label">Log</span>
          <span
            v-if="alertBadge"
            class="dock-tab-alert"
            :class="alertBadge.level"
            :title="alertBadge.level === 'error' ? 'Unread errors' : 'Unread warnings'"
          >{{ alertBadge.count }}</span>
          <span v-else class="dock-tab-count">{{ logs.length }}</span>
        </button>
        <button
          type="button"
          role="tab"
          class="dock-tab"
          :class="{ active: activeTab === 'history' }"
          :aria-selected="activeTab === 'history'"
          @click="onTabClick('history', $event)"
        >
          <span class="dock-tab-label">History</span>
          <span v-if="history.length" class="dock-tab-count">{{ history.length }}</span>
        </button>
      </div>

      <div class="dock-controls">
        <template v-if="activeTab === 'log'">
          <label class="autoscroll-toggle" title="Auto-scroll to latest log" @click.stop>
            <span class="autoscroll-label">Auto-scroll</span>
            <input type="checkbox" v-model="autoScroll" />
            <span class="toggle-track"><span class="toggle-thumb"></span></span>
          </label>
          <button class="btn-clear-dock" type="button" title="Clear log" @click.stop="emit('clearLogs')">
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true">
              <path d="M2.5 3.5h6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
              <path d="M4.2 3.5V2.8a.8.8 0 01.8-.8h1a.8.8 0 01.8.8v.7" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
              <path d="M3.2 3.5l.4 5.2a.8.8 0 00.8.7h2.2a.8.8 0 00.8-.7l.4-5.2" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>
            </svg>
            <span>Clear</span>
          </button>
        </template>
        <template v-else>
          <button
            v-if="history.length"
            class="btn-clear-dock"
            type="button"
            title="Clear session history"
            @click.stop="emit('clearHistory')"
          >
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true">
              <path d="M2.5 3.5h6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
              <path d="M4.2 3.5V2.8a.8.8 0 01.8-.8h1a.8.8 0 01.8.8v.7" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
              <path d="M3.2 3.5l.4 5.2a.8.8 0 00.8.7h2.2a.8.8 0 00.8-.7l.4-5.2" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>
            </svg>
            <span>Clear</span>
          </button>
        </template>
      </div>
    </div>

    <div v-show="!collapsed" class="dock-body">
      <div v-show="activeTab === 'log'" ref="listEl" class="log-list" role="tabpanel" @scroll="onLogScroll">
        <p v-if="logs.length === 0" class="panel-empty">
          Waiting to run...
        </p>
        <div v-for="(log, i) in logs" :key="i" class="log-row" :class="log.level">
          <span class="log-time">{{ log.time }}</span>
          <span v-if="log.level !== 'info'" class="log-level" :class="log.level">
            {{ log.level === 'error' ? 'ERR' : 'WRN' }}
          </span>
          <span class="log-text">{{ log.text }}</span>
        </div>
      </div>

      <InferenceHistory
        v-show="activeTab === 'history'"
        role="tabpanel"
        :items="history"
        :active-id="activeHistoryId"
        :content-height="contentHeight"
        @select="emit('selectHistory', $event)"
      />
    </div>
  </div>
</template>

<style scoped>
.bottom-dock {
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
.bottom-dock.collapsed { height: auto; }

.resize-handle {
  position: absolute; top: 0; left: 0; right: 0; height: 6px;
  cursor: ns-resize; z-index: 5;
}
.resize-handle::after {
  content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: transparent; transition: background 0.2s;
}
.resize-handle:hover::after { background: var(--accent-violet); }
.resize-handle:focus-visible { outline: none; }
.resize-handle:focus-visible::after { background: var(--accent-violet); height: 3px; }

.dock-header {
  flex-shrink: 0;
  display: flex; align-items: stretch;
  min-height: 32px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-faint);
  user-select: none;
}
.bottom-dock.collapsed .dock-header { border-bottom: none; }

.dock-collapse {
  display: flex; align-items: center; justify-content: center;
  width: 32px; flex-shrink: 0;
  background: transparent; border: none;
  color: var(--text-muted); cursor: pointer;
  border-right: 1px solid var(--border-faint);
  transition: background 0.2s, color 0.2s;
}
.dock-collapse:hover { background: var(--bg-elevated); color: var(--text-secondary); }
.dock-chevron { transition: transform 0.2s ease; }
.dock-chevron.collapsed { transform: rotate(-90deg); }

.dock-tabs {
  display: flex; align-items: stretch; flex: 1; min-width: 0;
}
.dock-tab {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 0 14px;
  background: transparent;
  border: none;
  border-right: 1px solid var(--border-faint);
  color: var(--text-muted);
  cursor: pointer;
  font-family: var(--font-mono);
  font-size: 10px; font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  transition: color 0.2s, background 0.2s;
  position: relative;
}
.dock-tab:hover { color: var(--text-secondary); background: var(--bg-elevated); }
.dock-tab.active {
  color: var(--text-primary);
  background: var(--bg-panel);
}
.dock-tab.active::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: var(--accent-violet);
}
.dock-tab-count {
  font-size: 9px; padding: 1px 5px;
  background: rgba(255,255,255,0.05);
  border-radius: 8px; color: var(--text-muted);
}
.dock-tab.active .dock-tab-count { color: var(--text-secondary); }

.dock-tab.has-unseen-alerts::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: var(--accent-rose);
  animation: dock-tab-alert-bar 1.2s ease-in-out infinite;
  z-index: 1;
}
.dock-tab.has-unseen-alerts.unseen-warn-only::before {
  background: #fbbf24;
}
.dock-tab.has-unseen-alerts {
  color: var(--text-secondary);
}

.dock-tab-alert {
  font-size: 9px; min-width: 16px; padding: 1px 5px;
  border-radius: 8px; font-weight: 600; text-align: center;
  animation: alert-badge-pulse 1.2s ease-in-out infinite;
}
.dock-tab-alert.error {
  background: rgba(244,63,94,0.28);
  color: #fb7185;
  box-shadow: 0 0 0 1px rgba(244,63,94,0.35);
}
.dock-tab-alert.warn {
  background: rgba(251,191,36,0.22);
  color: #fbbf24;
  box-shadow: 0 0 0 1px rgba(251,191,36,0.3);
}

@keyframes dock-tab-alert-bar {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.25; }
}
@keyframes alert-badge-pulse {
  0%, 100% { transform: scale(1); box-shadow: 0 0 0 0 transparent; }
  50% { transform: scale(1.06); }
}

.dock-controls {
  display: flex; align-items: center; gap: 8px;
  padding: 0 10px; margin-left: auto; flex-shrink: 0;
}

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

.btn-clear-dock {
  display: inline-flex; align-items: center; gap: 5px;
  height: 22px; padding: 0 8px;
  border-radius: 5px;
  color: var(--accent-rose);
  border: 1px solid rgba(244,63,94,0.28);
  background: rgba(244,63,94,0.08);
  cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body); font-size: 10px;
}
.btn-clear-dock span { line-height: 1; }
.btn-clear-dock:hover {
  color: #fb7185;
  border-color: rgba(244,63,94,0.42);
  background: rgba(244,63,94,0.14);
}

.dock-body {
  flex: 1; min-height: 0;
  display: flex; flex-direction: column;
  overflow: hidden;
}
.dock-body :deep(.history-dock) {
  flex: 1; min-height: 0;
}

.log-list {
  flex: 1; min-height: 0;
  overflow-y: auto; padding: 6px 8px 10px;
  font-family: var(--font-mono); font-size: 10.5px;
  line-height: 1.5;
}
.panel-empty {
  color: var(--text-muted); text-align: center;
  padding: 18px 10px; font-family: var(--font-mono);
  font-size: 10px; letter-spacing: 0.06em;
}
.log-row {
  display: flex; gap: 8px; padding: 2px 10px;
  border-radius: 3px; transition: background 0.15s;
  border-left: 2px solid transparent;
}
.log-row:hover { background: var(--bg-surface); }
.log-row.warn {
  background: rgba(251,191,36,0.06);
  border-left-color: var(--log-warn);
}
.log-row.error {
  background: rgba(244,63,94,0.08);
  border-left-color: var(--log-error);
}
.log-time { color: var(--text-muted); flex-shrink: 0; user-select: none; font-size: 9.5px; opacity: 0.6; }
.log-level {
  flex-shrink: 0; align-self: flex-start; margin-top: 1px;
  font-size: 8px; font-weight: 700; letter-spacing: 0.06em;
  padding: 1px 4px; border-radius: 3px; line-height: 1.3;
}
.log-level.warn {
  color: var(--log-warn);
  background: rgba(251,191,36,0.12);
}
.log-level.error {
  color: var(--log-error);
  background: rgba(244,63,94,0.14);
}
.log-text { white-space: pre-wrap; word-break: break-all; }
.log-row.info  .log-text { color: var(--log-info); }
.log-row.warn  .log-text { color: var(--log-warn); }
.log-row.error .log-text { color: var(--log-error); }
:global(html.light) .log-row.info .log-text { font-weight: 500; }
:global(html.light) .log-time { opacity: 0.85; }
</style>
