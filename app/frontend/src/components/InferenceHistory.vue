<script setup lang="ts">
import type { Fixation } from './ImageCanvas.vue'

export interface InferHistoryItem {
  id: string
  filename: string
  model: string
  timestamp: number
  thumbnail: string
  original: string
  saliency: string
  saliencyRaw: string
  width: number
  height: number
  nativeWidth: number
  nativeHeight: number
  fixations: Fixation[]
}

defineProps<{
  items: InferHistoryItem[]
  activeId: string | null
}>()

const emit = defineEmits<{
  select: [id: string]
  clear: []
}>()

function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString(undefined, { hour12: false, hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <section v-if="items.length" class="history-card">
    <div class="history-header">
      <span class="history-title">History</span>
      <button class="btn-clear" type="button" title="Clear session history" @click="emit('clear')">Clear</button>
    </div>
    <ul class="history-list">
      <li v-for="item in items" :key="item.id">
        <button
          type="button"
          class="history-item"
          :class="{ active: activeId === item.id }"
          @click="emit('select', item.id)"
        >
          <img :src="item.thumbnail" :alt="item.filename" class="history-thumb" />
          <div class="history-meta">
            <p class="history-name" :title="item.filename">{{ item.filename }}</p>
            <p class="history-sub">
              <span class="history-model">DeepGaze{{ item.model }}</span>
              <span class="history-time">{{ formatTime(item.timestamp) }}</span>
            </p>
          </div>
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.history-card {
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 10px 12px;
  display: flex; flex-direction: column; gap: 8px;
  box-shadow: var(--shadow-card);
  max-height: 220px;
}
.history-header {
  display: flex; align-items: center; justify-content: space-between;
}
.history-title {
  font-size: 10px; font-weight: 500; letter-spacing: 0.1em;
  text-transform: uppercase; color: var(--text-muted);
}
.btn-clear {
  font-size: 10px; padding: 2px 8px; border-radius: 10px;
  background: transparent; border: 1px solid var(--border-faint);
  color: var(--text-muted); cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body);
}
.btn-clear:hover { color: var(--text-secondary); border-color: var(--border-soft); }

.history-list {
  list-style: none; margin: 0; padding: 0;
  overflow-y: auto; display: flex; flex-direction: column; gap: 4px;
}
.history-item {
  width: 100%; display: flex; align-items: center; gap: 8px;
  padding: 5px 6px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid transparent;
  cursor: pointer; text-align: left; transition: all 0.2s ease;
}
.history-item:hover {
  background: var(--bg-elevated);
  border-color: var(--border-faint);
}
.history-item.active {
  background: rgba(124,58,237,0.1);
  border-color: rgba(124,58,237,0.28);
}

.history-thumb {
  width: 36px; height: 36px; flex-shrink: 0;
  object-fit: cover; border-radius: 4px;
  background: var(--bg-inset);
}
.history-meta { flex: 1; min-width: 0; }
.history-name {
  font-size: 11px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.history-sub {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  margin-top: 2px;
}
.history-model {
  font-size: 9.5px; color: var(--text-accent);
  font-family: var(--font-mono);
}
.history-time {
  font-size: 9.5px; color: var(--text-muted);
  font-family: var(--font-mono); flex-shrink: 0;
}
</style>
