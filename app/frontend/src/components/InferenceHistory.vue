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
  /** Available height (px) in the dock content area; used to enable multi-row wrap. */
  contentHeight: number
}>()

const emit = defineEmits<{
  select: [id: string]
}>()

/** ~88px card + padding — second row when the dock is tall enough. */
const WRAP_MIN_HEIGHT = 168

function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString(undefined, { hour12: false, hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <div
    class="history-dock"
    :class="{ 'history-dock--wrap': contentHeight >= WRAP_MIN_HEIGHT }"
  >
    <p v-if="items.length === 0" class="panel-empty">
      Results from single or batch analysis appear here — newest on the left.
    </p>
    <ul v-else class="history-strip">
      <li v-for="item in items" :key="item.id" class="history-cell">
        <button
          type="button"
          class="history-card"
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
  </div>
</template>

<style scoped>
.history-dock {
  flex: 1; min-height: 0;
  display: flex; flex-direction: column;
  overflow: hidden;
  container-type: size;
}

.panel-empty {
  flex: 1;
  display: flex; align-items: center; justify-content: center;
  color: var(--text-muted); text-align: center;
  padding: 16px 20px; font-family: var(--font-mono);
  font-size: 10px; letter-spacing: 0.04em; line-height: 1.5;
}

.history-strip {
  list-style: none; margin: 0; padding: 8px 10px;
  display: flex; flex-direction: row; flex-wrap: nowrap;
  gap: 8px;
  overflow-x: auto; overflow-y: hidden;
  flex: 1; min-height: 0;
  align-items: flex-start;
}

.history-dock--wrap .history-strip {
  flex-wrap: wrap;
  overflow: auto;
  align-content: flex-start;
}

.history-cell {
  flex: 0 0 auto;
}

.history-card {
  width: 128px;
  display: flex; flex-direction: column; gap: 6px;
  padding: 6px;
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  cursor: pointer; text-align: left;
  transition: border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
}
.history-card:hover {
  background: var(--bg-elevated);
  border-color: var(--border-soft);
}
.history-card.active {
  background: rgba(124,58,237,0.1);
  border-color: rgba(124,58,237,0.35);
  box-shadow: 0 0 0 1px rgba(124,58,237,0.12);
}

.history-thumb {
  width: 100%; height: 72px;
  object-fit: cover; border-radius: 4px;
  background: var(--bg-inset);
  display: block;
}
.history-meta { min-width: 0; }
.history-name {
  font-size: 10.5px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.history-sub {
  display: flex; align-items: center; justify-content: space-between; gap: 4px;
  margin-top: 2px;
}
.history-model {
  font-size: 9px; color: var(--text-accent);
  font-family: var(--font-mono);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.history-time {
  font-size: 9px; color: var(--text-muted);
  font-family: var(--font-mono); flex-shrink: 0;
}
</style>
