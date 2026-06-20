<script setup lang="ts">
export interface BatchResultItem {
  file_id: string
  filename: string
  preview: string
  status: 'pending' | 'running' | 'ok' | 'error'
  error?: string
  saliency?: string
}

const props = defineProps<{
  items: BatchResultItem[]
  model: string
}>()

function displaySrc(item: BatchResultItem) {
  return item.status === 'ok' && item.saliency ? item.saliency : item.preview
}

function downloadItem(item: BatchResultItem) {
  if (!item.saliency) return
  const a = document.createElement('a')
  a.href = item.saliency
  a.download = `${item.filename}_saliency_${props.model}.png`
  a.click()
}
</script>

<template>
  <div class="batch-grid">
    <article
      v-for="item in items" :key="item.file_id"
      class="batch-card" :class="item.status"
    >
      <div class="card-image-wrap">
        <img :src="displaySrc(item)" :alt="item.filename" class="card-image" />
        <div v-if="item.status === 'running'" class="card-overlay">
          <span class="card-spinner"></span>
          <span class="card-status-label">Analyzing</span>
        </div>
        <div v-else-if="item.status === 'pending'" class="card-overlay muted">
          <span class="card-status-label">Pending</span>
        </div>
        <div v-else-if="item.status === 'error'" class="card-overlay error">
          <span class="card-status-label">Failed</span>
        </div>
      </div>
      <div class="card-footer">
        <p class="card-name" :title="item.filename">{{ item.filename }}</p>
        <button
          v-if="item.status === 'ok' && item.saliency"
          class="btn-card-dl"
          title="Download saliency map"
          @click.stop="downloadItem(item)"
        >
          <svg width="13" height="13" viewBox="0 0 15 15" fill="none">
            <path d="M7.5 2v7.5M4.5 6.5L7.5 9.5l3-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2.5 11.5v1a1 1 0 001 1h8a1 1 0 001-1v-1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
        </button>
      </div>
      <p v-if="item.status === 'error' && item.error" class="card-error">{{ item.error }}</p>
    </article>
  </div>
</template>

<style scoped>
.batch-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 14px;
  flex: 1;
  align-content: start;
}

.batch-card {
  background: var(--glass-bg);
  border: 1px solid var(--border-faint);
  border-radius: var(--radius-md);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
.batch-card.running { border-color: rgba(124,58,237,0.35); }
.batch-card.ok { border-color: rgba(94,234,212,0.2); }
.batch-card.error { border-color: rgba(244,63,94,0.25); }

.card-image-wrap {
  position: relative;
  aspect-ratio: 4 / 3;
  background: var(--bg-inset);
  overflow: hidden;
}
.card-image {
  width: 100%; height: 100%;
  object-fit: cover;
  display: block;
}
.card-overlay {
  position: absolute; inset: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
  background: var(--scrim);
  backdrop-filter: blur(2px);
}
.card-overlay.muted { background: var(--scrim-soft); }
.card-overlay.error { background: var(--scrim-error); }

.card-spinner {
  width: 22px; height: 22px;
  border: 2px solid rgba(255,255,255,0.2);
  border-top-color: var(--accent-violet);
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.card-status-label {
  font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--text-secondary);
}

.card-footer {
  display: flex; align-items: center; gap: 6px;
  padding: 8px 10px;
}
.card-name {
  flex: 1; min-width: 0;
  font-size: 11px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.btn-card-dl {
  flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  width: 26px; height: 26px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  color: var(--text-muted);
  transition: all 0.2s ease;
}
.btn-card-dl:hover {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.28);
  background: var(--bg-elevated);
}

.card-error {
  padding: 0 10px 8px;
  font-size: 10px; color: var(--accent-rose);
  line-height: 1.4;
}
</style>
