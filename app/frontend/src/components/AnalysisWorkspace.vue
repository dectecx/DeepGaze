<script setup lang="ts">
import ImageCanvas from './ImageCanvas.vue'
import type { Fixation } from './ImageCanvas.vue'
import BatchResultsGrid from './BatchResultsGrid.vue'
import type { BatchResultItem } from './BatchResultsGrid.vue'

defineProps<{
  workspaceView: 'single' | 'batch'
  hasBatchQueue: boolean
  batchResults: BatchResultItem[]
  batchUploadsCount: number
  pendingBatchCount: number
  model: string
  batchProgressLabel: string
  showBatchHistoryHint: boolean
  imageSrc: string
  saliencySrc: string
  saliencyRawSrc: string
  activeDisplaySrc: string
  viewTab: 'original' | 'saliency' | 'raw'
  displayW: number
  displayH: number
  imageW: number
  imageH: number
  viewingModel: string
  fixations: Fixation[]
  fitView: boolean
  historyCount: number
  loading: boolean
}>()

const emit = defineEmits<{
  'update:viewTab': [tab: 'original' | 'saliency' | 'raw']
  'update:fixations': [fixations: Fixation[]]
  'toggle-fit-view': []
  download: []
  'show-batch-view': []
  'cancel-all-pending': []
  'clear-completed': []
  'focus-history': []
  select: [fileId: string]
  cancel: [fileId: string]
}>()
</script>

<template>
  <section class="workspace">
    <div class="workspace-scroll">
    <template v-if="workspaceView === 'batch' && hasBatchQueue">
      <div class="batch-header">
        <div>
          <p class="batch-title">Batch Results</p>
          <p class="batch-sub">{{ batchUploadsCount }} in queue · {{ pendingBatchCount }} pending · DeepGaze{{ model }}</p>
        </div>
        <div class="batch-header-actions">
          <p v-if="batchProgressLabel" class="batch-progress">{{ batchProgressLabel }}</p>
          <button
            v-if="pendingBatchCount"
            type="button"
            class="btn-batch-action btn-batch-action--pending"
            @click="emit('cancel-all-pending')"
          >
            Cancel all pending
          </button>
          <button
            v-if="batchResults.some(r => r.status === 'ok' || r.status === 'error')"
            type="button"
            class="btn-batch-action btn-batch-action--completed"
            @click="emit('clear-completed')"
          >
            Clear completed
          </button>
        </div>
      </div>

      <transition name="tip">
        <div v-if="showBatchHistoryHint" class="batch-history-hint">
          <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
            <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
            <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
          <p class="batch-history-hint-text">
            Click a completed card for full view, or open
            <button type="button" class="batch-history-link" @click="emit('focus-history')">History</button>
            below (newest on the left).
          </p>
        </div>
      </transition>

      <BatchResultsGrid
        :items="batchResults"
        :model="model"
        @select="emit('select', $event)"
        @cancel="emit('cancel', $event)"
      />
    </template>

    <template v-else-if="imageSrc">
    <div class="tab-row">
      <div class="tab-bar">
        <button :class="{ active: viewTab === 'original' }" @click="emit('update:viewTab', 'original')">Original</button>
        <button :class="{ active: viewTab === 'saliency' }" :disabled="!saliencySrc" @click="saliencySrc && emit('update:viewTab', 'saliency')">Overlay</button>
        <button :class="{ active: viewTab === 'raw' }" :disabled="!saliencyRawSrc" @click="saliencyRawSrc && emit('update:viewTab', 'raw')">Raw</button>
        <button
          v-if="hasBatchQueue"
          type="button"
          class="tab-batch-link"
          @click="emit('show-batch-view')"
        >
          Batch Results
          <span class="tab-batch-count">{{ batchUploadsCount }}</span>
        </button>
      </div>
      <div class="tab-actions">
        <button class="btn-icon" :class="{ active: fitView }" :title="fitView ? 'Fit to view (click to fill width)' : 'Fill width (click to fit to view)'" @click="emit('toggle-fit-view')">
          <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
            <rect x="2.5" y="2.5" width="10" height="10" rx="1.5" stroke="currentColor" stroke-width="1.2"/>
            <path d="M5 5l-.001 0M10 5h0M5 10h0M10 10h0" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
            <path d="M6 6l3 3M6 9V6h0M6 6h3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </button>
        <button v-if="activeDisplaySrc" class="btn-download" title="Download current view" @click="emit('download')">
          <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
            <path d="M7.5 2v7.5M4.5 6.5L7.5 9.5l3-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2.5 11.5v1a1 1 0 001 1h8a1 1 0 001-1v-1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
        </button>
      </div>
    </div>

    <ImageCanvas
      :image-src="imageSrc"
      :saliency-src="activeDisplaySrc"
      :width="displayW" :height="displayH"
      :native-width="imageW" :native-height="imageH"
      :model-name="viewingModel" :fixations="fixations"
      :fit-view="fitView"
      @update:fixations="emit('update:fixations', $event)"
    />
    </template>

    <div v-else class="empty-state">
      <div class="empty-eye">
        <svg width="72" height="72" viewBox="0 0 72 72" fill="none">
          <ellipse cx="36" cy="36" rx="30" ry="18" stroke="currentColor" stroke-width="1.6"/>
          <circle cx="36" cy="36" r="10" stroke="currentColor" stroke-width="1.4"/>
          <circle cx="36" cy="36" r="4" fill="currentColor" opacity="0.6"/>
          <circle cx="38.5" cy="33.5" r="1.5" fill="currentColor" opacity="0.8"/>
        </svg>
      </div>
      <p class="empty-title">Upload image(s) to start analysis</p>
      <p class="empty-body">Drag to the left panel, or select multiple with Ctrl/Shift+click</p>
      <p v-if="historyCount" class="empty-body history-hint">
        Or pick a result from the <button type="button" class="empty-history-link" @click="emit('focus-history')">History</button> panel below
      </p>
    </div>

    </div>

    <transition name="fade">
      <div v-if="loading && workspaceView === 'single'" class="loading-veil">
        <div class="loading-orb"></div>
        <p class="loading-label">Analyzing</p>
        <p class="loading-sub">Running model inference, please wait</p>
      </div>
    </transition>
  </section>
</template>

<style scoped>
/* ── Workspace ── */
.workspace {
  min-height: 0; overflow: hidden;
  display: flex; flex-direction: column;
  position: relative;
}
/* Inner scroll area; the workspace itself stays put so .loading-veil (inset:0)
   always covers the visible viewport and keeps its text centered, even when a
   tall image scrolls. */
.workspace-scroll {
  flex: 1; min-height: 0; overflow-y: auto;
  display: flex; flex-direction: column;
  padding: 18px 20px;
}

.batch-header {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
  margin-bottom: 14px; flex-shrink: 0;
}
.batch-header-actions {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px;
}
.btn-batch-action {
  font-size: 10px; padding: 4px 10px; border-radius: var(--radius-sm);
  background: var(--bg-surface); border: 1px solid var(--border-faint);
  color: var(--text-muted); cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body); white-space: nowrap;
}
.btn-batch-action--pending {
  color: var(--accent-rose);
  border-color: rgba(244,63,94,0.28);
  background: rgba(244,63,94,0.08);
}
.btn-batch-action--pending:hover {
  color: #fb7185;
  border-color: rgba(244,63,94,0.42);
  background: rgba(244,63,94,0.14);
}
.btn-batch-action--completed {
  color: var(--accent-teal);
  border-color: rgba(94,234,212,0.28);
  background: rgba(94,234,212,0.08);
}
.btn-batch-action--completed:hover {
  color: #5eead4;
  border-color: rgba(94,234,212,0.42);
  background: rgba(94,234,212,0.14);
}
.tab-batch-link {
  display: inline-flex; align-items: center; gap: 6px;
  margin-left: 6px; padding: 4px 10px;
  border-radius: var(--radius-sm);
  background: rgba(124,58,237,0.1);
  border: 1px solid rgba(124,58,237,0.22);
  color: var(--text-accent);
  font-size: 11px; font-weight: 500; cursor: pointer;
  transition: all 0.2s ease;
}
.tab-batch-link:hover {
  background: rgba(124,58,237,0.16);
  border-color: rgba(124,58,237,0.32);
}
.tab-batch-count {
  font-family: var(--font-mono); font-size: 9px;
  padding: 1px 5px; border-radius: 8px;
  background: rgba(255,255,255,0.06); color: var(--text-secondary);
}
.batch-title {
  font-family: var(--font-display);
  font-size: 18px; font-weight: 400; letter-spacing: 0.04em;
  color: var(--text-primary);
}
.batch-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
.batch-progress {
  font-family: var(--font-mono); font-size: 11px;
  color: var(--text-accent);
}
.batch-history-hint {
  display: flex; gap: 8px; align-items: flex-start;
  margin-bottom: 12px; padding: 10px 12px;
  border-radius: var(--radius-md);
  background: rgba(94,234,212,0.06);
  border: 1px solid rgba(94,234,212,0.18);
  color: var(--accent-teal);
  flex-shrink: 0;
}
.batch-history-hint-text {
  font-size: 11px; line-height: 1.45; color: var(--text-secondary);
}
.batch-history-link,
.empty-history-link {
  display: inline; padding: 0; margin: 0;
  background: none; border: none;
  color: var(--text-accent); font: inherit;
  text-decoration: underline; text-underline-offset: 2px;
  cursor: pointer;
}
.batch-history-link:hover,
.empty-history-link:hover { color: var(--accent-violet); }

.tab-row {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 14px; flex-shrink: 0;
}
.tab-bar {
  display: flex; gap: 1px;
  background: var(--bg-surface);
  border-radius: var(--radius-sm);
  padding: 3px; width: fit-content;
  border: 1px solid var(--border-faint);
}
.tab-actions { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.btn-download, .btn-icon {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  color: var(--text-secondary);
  transition: all 0.2s ease;
}
.btn-download:hover, .btn-icon:hover {
  background: var(--bg-elevated); color: var(--accent-violet);
  border-color: rgba(167,139,250,0.28);
}
.btn-icon.active {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.4);
  background: rgba(167,139,250,0.1);
}
.tab-bar button {
  font-size: 11.5px; padding: 4px 14px;
  border-radius: 5px; border: none;
  background: transparent;
  color: var(--text-muted);
  transition: all 0.2s ease; letter-spacing: 0.03em;
}
.tab-bar button.active { background: var(--bg-elevated); color: var(--text-primary); font-weight: 500; }
.tab-bar button:disabled { opacity: 0.25; cursor: not-allowed; }

/* Empty state */
.empty-state {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 14px;
}
.empty-eye {
  color: var(--accent-violet);
  opacity: 0.55;
  animation: float 5s ease-in-out infinite;
  filter: drop-shadow(0 0 12px rgba(124, 58, 237, 0.35));
}
@keyframes float { 0%,100%{ transform: translateY(0); } 50%{ transform: translateY(-10px); } }
.empty-title {
  font-family: var(--font-display);
  font-size: 22px; font-weight: 300; letter-spacing: 0.04em;
  color: var(--text-secondary);
}
.empty-body { font-size: 11px; color: var(--text-muted); letter-spacing: 0.05em; opacity: 0.8; }
.history-hint { color: var(--text-accent); opacity: 0.85; }

/* Loading veil */
.loading-veil {
  position: absolute; inset: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px;
  background: var(--scrim);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}
.loading-orb {
  width: 48px; height: 48px; border-radius: 50%;
  border: 1px solid var(--border-soft);
  border-top-color: var(--accent-violet);
  box-shadow: 0 0 20px rgba(124,58,237,0.2);
  animation: spin 1.1s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
.loading-label {
  font-family: var(--font-display);
  font-size: 22px; font-weight: 300; letter-spacing: 0.12em;
  color: var(--text-secondary);
}
.loading-sub { font-size: 11px; color: var(--text-muted); }

/* Transitions */
.tip-enter-active { transition: all 0.3s ease; }
.tip-leave-active { transition: all 0.2s ease; }
.tip-enter-from, .tip-leave-to { opacity: 0; transform: translateY(-5px); }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
