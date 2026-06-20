<script setup lang="ts">
import { ref } from 'vue'
import ModelConfig from './ModelConfig.vue'
import type { ModelConfig as ModelConfigType } from './ModelConfig.vue'
import UploadStoragePanel from './UploadStoragePanel.vue'
import type { UploadsStatus } from '../api/deepgaze'

defineProps<{
  config: ModelConfigType
  hasCuda: boolean
  hasBatchQueue: boolean
  imageSrc: string
  batchInfoTooltip: string
  batchUploadsCount: number
  pendingBatchCount: number
  workspaceView: 'single' | 'batch'
  fixationsCount: number
  canInfer: boolean
  loading: boolean
  uploading: boolean
  runButtonLabel: string
}>()

const emit = defineEmits<{
  'update:config': [v: ModelConfigType]
  files: [files: FileList | File[]]
  run: []
  log: [text: string, level?: 'info' | 'warn' | 'error']
  refreshed: [status: UploadsStatus]
}>()

const storagePanel = ref<InstanceType<typeof UploadStoragePanel> | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const isDraggingOver = ref(false)

function triggerFilePicker() {
  fileInput.value?.click()
}

function onFileInput(e: Event) {
  const input = e.target as HTMLInputElement
  const list = input.files
  if (list?.length) emit('files', list)
  input.value = ''
}

function onDrop(e: DragEvent) {
  isDraggingOver.value = false
  const list = e.dataTransfer?.files
  if (list?.length) emit('files', list)
}

defineExpose({
  refreshStorage: () => storagePanel.value?.refresh(),
})
</script>

<template>
  <aside class="sidebar">
    <div class="sidebar-inner">

      <!-- Upload -->
      <div class="upload-zone-wrap">
        <span v-if="!hasBatchQueue" class="batch-info-wrap">
          <button
            type="button"
            class="batch-info-btn"
            aria-label="Batch upload info"
            @click.stop
          >
            <svg width="13" height="13" viewBox="0 0 13 13" fill="none" aria-hidden="true">
              <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
              <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
            </svg>
          </button>
          <span role="tooltip" class="batch-info-tooltip">{{ batchInfoTooltip }}</span>
        </span>
        <div class="upload-zone" :class="{ over: isDraggingOver, filled: hasBatchQueue || !!imageSrc }"
          role="button" tabindex="0"
          :aria-label="hasBatchQueue || imageSrc ? 'Add more images' : 'Upload image, choose files'"
          @dragover.prevent="isDraggingOver = true"
          @dragleave="isDraggingOver = false"
          @drop.prevent="onDrop"
          @click="triggerFilePicker"
          @keydown.enter.prevent="triggerFilePicker"
          @keydown.space.prevent="triggerFilePicker">
        <input ref="fileInput" type="file" accept="image/*" multiple hidden @change="onFileInput" />
        <template v-if="!hasBatchQueue">
          <svg class="upload-icon-svg" width="28" height="28" viewBox="0 0 28 28" fill="none">
            <rect x="3" y="7" width="22" height="16" rx="2" stroke="currentColor" stroke-width="1.1"/>
            <circle cx="10.5" cy="13.5" r="2.2" stroke="currentColor" stroke-width="1.1"/>
            <path d="M3 19.5l6-5 4.5 4.5 3.5-3.5 7 4.5" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
            <path d="M18 3l0 6M15.5 5.5L18 3l2.5 2.5" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          <p class="up-title">Upload Image(s)</p>
          <p class="up-sub">Drag & drop or click · Ctrl/Shift+click for batch · JPG PNG WEBP</p>
        </template>
        <template v-else>
          <svg class="upload-icon-svg" width="28" height="28" viewBox="0 0 28 28" fill="none">
            <rect x="3" y="7" width="22" height="16" rx="2" stroke="currentColor" stroke-width="1.1"/>
            <circle cx="10.5" cy="13.5" r="2.2" stroke="currentColor" stroke-width="1.1"/>
            <path d="M3 19.5l6-5 4.5 4.5 3.5-3.5 7 4.5" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
          </svg>
          <p class="up-title">Queue · {{ batchUploadsCount }} images</p>
          <p class="up-sub">{{ pendingBatchCount }} pending · click or drop to add more</p>
        </template>
        </div>
      </div>

      <!-- Model config -->
      <ModelConfig
        :model-value="config"
        :has-cuda="hasCuda"
        @update:model-value="emit('update:config', $event)"
      />

      <!-- III hint -->
      <transition name="tip">
        <div v-if="config.model === 'III' && workspaceView === 'single'" class="scanpath-tip">
          <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
            <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
            <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
          <div>
            <p class="tip-title">Scanpath Mode</p>
            <p class="tip-body">Left-click add · Right-click delete · Drag to adjust</p>
            <span v-if="fixationsCount > 0" class="tip-count">{{ fixationsCount }} fixation(s)</span>
          </div>
        </div>
      </transition>

      <transition name="tip">
        <div v-if="hasBatchQueue && config.model === 'III'" class="scanpath-tip batch-tip">
          <svg width="13" height="13" viewBox="0 0 13 13" fill="none" style="flex-shrink:0;margin-top:1px">
            <circle cx="6.5" cy="6.5" r="5.5" stroke="currentColor" stroke-width="1.1"/>
            <path d="M6.5 5.5v3.5M6.5 4v.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
          <div>
            <p class="tip-title">Batch + III</p>
            <p class="tip-body">Batch mode uses image center as fixation for each image.</p>
          </div>
        </div>
      </transition>

      <!-- Run -->
      <button class="btn-run" :disabled="!canInfer" @click="emit('run')">
        <span v-if="loading || uploading" class="run-spinner"></span>
        <template v-else>
          <svg width="11" height="11" viewBox="0 0 11 11" fill="currentColor"><path d="M2 1.5l7.5 4-7.5 4z"/></svg>
          {{ runButtonLabel }}
        </template>
      </button>

      <UploadStoragePanel ref="storagePanel" :on-log="(t, l) => emit('log', t, l)" @refreshed="emit('refreshed', $event)" />
    </div>
  </aside>
</template>

<style scoped>
/* ── Sidebar ── */
.sidebar {
  min-height: 0; overflow-y: auto;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border-faint);
}
.sidebar-inner { display: flex; flex-direction: column; gap: 9px; padding: 14px 12px 28px; }

/* ── Upload ── */
.upload-zone-wrap {
  position: relative;
}
.batch-info-wrap {
  position: absolute; top: 8px; right: 8px;
  z-index: 4;
  display: inline-flex; align-items: center;
}
.batch-info-btn {
  display: inline-flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; padding: 0;
  border: none; border-radius: 50%;
  background: var(--bg-elevated);
  border: 1px solid var(--border-faint);
  color: var(--text-muted);
  cursor: help; transition: color 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}
.batch-info-btn:hover,
.batch-info-btn:focus-visible,
.batch-info-wrap:focus-within .batch-info-btn {
  color: var(--accent-violet);
  border-color: rgba(167,139,250,0.28);
  background: rgba(167,139,250,0.08);
  outline: none;
}
.batch-info-tooltip {
  position: absolute; right: 0; top: calc(100% + 6px);
  width: max-content; max-width: 220px;
  padding: 8px 10px; border-radius: var(--radius-sm);
  background: var(--bg-elevated);
  border: 1px solid var(--border-soft);
  box-shadow: var(--shadow-card);
  font-size: 10px; line-height: 1.45;
  color: var(--text-secondary); text-align: left;
  white-space: pre-line;
  pointer-events: none; opacity: 0; visibility: hidden;
  transition: opacity 0.15s ease, visibility 0.15s ease;
  z-index: 5;
}
.batch-info-wrap:hover .batch-info-tooltip,
.batch-info-wrap:focus-within .batch-info-tooltip {
  opacity: 1; visibility: visible;
}

.upload-zone {
  position: relative;
  border: 1px dashed var(--border-soft);
  border-radius: var(--radius-lg);
  padding: 20px 14px;
  cursor: pointer; text-align: center;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 7px;
  min-height: 108px;
  background: var(--bg-surface);
  transition: all 0.3s ease;
  overflow: hidden;
}
.upload-zone::after {
  content: '';
  position: absolute; inset: 0; border-radius: var(--radius-lg);
  background: radial-gradient(ellipse at 50% -20%, rgba(167,139,250,0.08) 0%, transparent 60%);
  opacity: 0; transition: opacity 0.3s;
  pointer-events: none;
  z-index: 0;
}
.upload-zone:hover::after, .upload-zone.over::after { opacity: 1; }
.upload-zone:focus-visible {
  outline: 2px solid var(--accent-violet);
  outline-offset: 2px;
}
.upload-zone:hover, .upload-zone.over {
  border-color: rgba(167,139,250,0.28);
  background: rgba(167,139,250,0.03);
}
.upload-icon-svg { color: var(--text-muted); transition: color 0.3s, transform 0.3s; position: relative; z-index: 1; }
.upload-zone:hover .upload-icon-svg { color: var(--accent-violet); transform: translateY(-2px); }
.up-title { font-size: 12.5px; font-weight: 500; color: var(--text-secondary); position: relative; z-index: 1; }
.up-sub { font-size: 10px; color: var(--text-muted); letter-spacing: 0.05em; position: relative; z-index: 1; }

/* ── Scanpath Tip ── */
.scanpath-tip {
  display: flex; gap: 8px; align-items: flex-start;
  padding: 10px 11px; border-radius: var(--radius-md);
  background: rgba(167,139,250,0.055);
  border: 1px solid rgba(167,139,250,0.14);
  color: var(--accent-violet);
}
.tip-title { font-size: 11px; font-weight: 500; color: var(--text-accent); margin-bottom: 2px; }
.tip-body { font-size: 10.5px; color: var(--text-secondary); }
.tip-count {
  display: inline-block; margin-top: 5px;
  font-size: 10px; font-family: var(--font-mono);
  padding: 1px 8px; border-radius: 10px;
  background: rgba(167,139,250,0.15); color: var(--text-accent);
}
.batch-tip { margin-top: -4px; }

/* ── Run Button ── */
.btn-run {
  position: relative; overflow: hidden;
  width: 100%; padding: 11px 16px;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, #4c3fb0 0%, #7c3aed 60%, #9d72ff 100%);
  border: 1px solid rgba(167,139,250,0.25);
  color: rgba(255,255,255,0.92);
  font-size: 12.5px; font-weight: 500; letter-spacing: 0.06em;
  display: flex; align-items: center; justify-content: center; gap: 8px;
  transition: all 0.25s ease;
}
.btn-run::before {
  content: '';
  position: absolute; inset: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.1), transparent);
  transform: translateX(-100%);
  transition: transform 0.7s ease;
}
.btn-run:hover:not(:disabled)::before { transform: translateX(100%); }
.btn-run:hover:not(:disabled) {
  box-shadow: 0 6px 28px rgba(124,58,237,0.45);
  transform: translateY(-1px);
}
.btn-run:disabled { opacity: 0.3; cursor: not-allowed; background: rgba(255,255,255,0.04); }
.run-spinner {
  width: 13px; height: 13px;
  border: 1.5px solid rgba(255,255,255,0.25);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
