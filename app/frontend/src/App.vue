<script setup lang="ts">
import { ref, onMounted } from 'vue'
import TheTopbar from './components/TheTopbar.vue'
import TheSidebar from './components/TheSidebar.vue'
import AnalysisWorkspace from './components/AnalysisWorkspace.vue'
import BottomDock from './components/BottomDock.vue'
import type { ModelConfig as ModelConfigType } from './components/ModelConfig.vue'
import { useLogSocket } from './composables/useLogSocket'
import { useTheme } from './composables/useTheme'
import { useUsageStats } from './composables/useUsageStats'
import { useUploadLimits } from './composables/useUploadLimits'
import { useGazeWorkspace } from './composables/useGazeWorkspace'
import { getSystemInfo } from './api/deepgaze'

const sidebar = ref<InstanceType<typeof TheSidebar> | null>(null)
const bottomDock = ref<InstanceType<typeof BottomDock> | null>(null)

const WS_URL = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/log`
const { logs, connected, addLog, clearLogs, onBatchProgress, onUploadsChanged, onStats } = useLogSocket(WS_URL)

// ── Theme ──
const { isDark, toggleTheme } = useTheme()

// ── Usage stats (online / cumulative visits / cumulative analyses) ──
const { stats, statVisits, statAnalyses, setStats, recordVisitIfNeeded } = useUsageStats()
onStats(setStats)

// ── Model configuration ──
const config = ref<ModelConfigType>({ model: 'IIE', device: 'cpu', resize: 1024, pixel_per_dva: 35.0, overlay_alpha: 0.5, include_raw_saliency: false })

// ── Upload quota / limits ──
const { uploadLimits, batchInfoTooltip, loadUploadLimits, validateFiles } = useUploadLimits()

// ── Core analysis workspace (single + batch + history + inference) ──
const workspace = useGazeWorkspace({
  config,
  addLog,
  limits: { loadUploadLimits, validateFiles },
  hooks: {
    refreshStorage: () => sidebar.value?.refreshStorage(),
    focusHistory: () => bottomDock.value?.focusTab('history'),
  },
})
const {
  imageSrc, imageW, imageH, fixations,
  saliencySrc, saliencyRawSrc, viewTab, viewingModel,
  fitView, toggleFitView, displayW, displayH, activeDisplaySrc,
  batchUploads, batchResults, workspaceView,
  hasBatchQueue, pendingBatchCount, runButtonLabel,
  batchProgressLabel, showBatchHistoryHint,
  history, activeHistoryId, canInfer, loading, uploading,
  showBatchView, openBatchItemSingle, selectHistory, clearHistory,
  handleFiles, runInfer, cancelBatchItem, cancelAllPending,
  clearCompletedBatch, downloadSaliency,
} = workspace

onBatchProgress(workspace.handleBatchProgress)
onUploadsChanged(workspace.handleUploadsChanged)

const hasCuda = ref(false)

onMounted(async () => {
  recordVisitIfNeeded()
  await loadUploadLimits()
  try {
    const info = await getSystemInfo()
    hasCuda.value = info.cuda_available
    if (info.cuda_available) addLog('[System] CUDA GPU detected; you can switch to GPU acceleration')
    else addLog('[System] No CUDA GPU detected; using CPU mode')
  } catch { addLog('[System] Connecting to backend...', 'warn') }
})
</script>

<template>
  <div class="app">
    <TheTopbar
      :is-dark="isDark"
      :stats="stats"
      :stat-visits="statVisits"
      :stat-analyses="statAnalyses"
      :connected="connected"
      @toggle-theme="toggleTheme"
    />

    <main class="layout">
      <TheSidebar
        ref="sidebar"
        :config="config"
        :has-cuda="hasCuda"
        :has-batch-queue="hasBatchQueue"
        :image-src="imageSrc"
        :batch-info-tooltip="batchInfoTooltip"
        :batch-uploads-count="batchUploads.length"
        :pending-batch-count="pendingBatchCount"
        :workspace-view="workspaceView"
        :fixations-count="fixations.length"
        :can-infer="canInfer"
        :loading="loading"
        :uploading="uploading"
        :run-button-label="runButtonLabel"
        @update:config="config = $event"
        @files="handleFiles"
        @run="runInfer"
        @log="addLog"
        @refreshed="uploadLimits = $event"
      />

      <AnalysisWorkspace
        :workspace-view="workspaceView"
        :has-batch-queue="hasBatchQueue"
        :batch-results="batchResults"
        :batch-uploads-count="batchUploads.length"
        :pending-batch-count="pendingBatchCount"
        :model="config.model"
        :batch-progress-label="batchProgressLabel"
        :show-batch-history-hint="showBatchHistoryHint"
        :image-src="imageSrc"
        :saliency-src="saliencySrc"
        :saliency-raw-src="saliencyRawSrc"
        :active-display-src="activeDisplaySrc"
        v-model:view-tab="viewTab"
        :display-w="displayW"
        :display-h="displayH"
        :image-w="imageW"
        :image-h="imageH"
        :viewing-model="viewingModel"
        :fixations="fixations"
        :fit-view="fitView"
        :history-count="history.length"
        :loading="loading"
        @update:fixations="fixations = $event"
        @toggle-fit-view="toggleFitView"
        @download="downloadSaliency"
        @show-batch-view="showBatchView"
        @cancel-all-pending="cancelAllPending"
        @clear-completed="clearCompletedBatch"
        @focus-history="bottomDock?.focusTab('history')"
        @select="openBatchItemSingle"
        @cancel="cancelBatchItem"
      />
    </main>

    <!-- Bottom log dock (VSCode-style, collapsible & resizable) -->
    <BottomDock
      ref="bottomDock"
      :logs="logs"
      :history="history"
      :active-history-id="activeHistoryId"
      @clear-logs="clearLogs"
      @select-history="selectHistory"
      @clear-history="clearHistory"
    />
  </div>
</template>

<style scoped>
.app { display: flex; flex-direction: column; height: 100vh; }
.layout { flex: 1; min-height: 0; display: grid; grid-template-columns: 290px 1fr; }
</style>
