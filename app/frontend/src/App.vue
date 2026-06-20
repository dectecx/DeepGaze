<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import TheTopbar from './components/TheTopbar.vue'
import TheSidebar from './components/TheSidebar.vue'
import AnalysisWorkspace from './components/AnalysisWorkspace.vue'
import BottomDock from './components/BottomDock.vue'
import { useLogStore } from './stores/log'
import { useStatsStore } from './stores/stats'
import { useUploadLimitsStore } from './stores/uploadLimits'
import { useSystemStore } from './stores/system'
import { useWorkspaceStore } from './stores/workspace'

const logStore = useLogStore()
const statsStore = useStatsStore()
const limitsStore = useUploadLimitsStore()
const systemStore = useSystemStore()
const workspace = useWorkspaceStore()

const { logs } = storeToRefs(logStore)
const { history, activeHistoryId, historyFocusSignal } = storeToRefs(workspace)

const bottomDock = ref<InstanceType<typeof BottomDock> | null>(null)

// Bridge: the workspace store requests history focus by bumping a signal
// (it cannot call the dock component's exposed method directly).
watch(historyFocusSignal, () => {
  bottomDock.value?.focusTab('history')
})

onMounted(() => {
  statsStore.recordVisitIfNeeded()
  limitsStore.loadUploadLimits()
  systemStore.loadSystemInfo()
  logStore.connect()
})
</script>

<template>
  <div class="app">
    <TheTopbar />

    <main class="layout">
      <TheSidebar />
      <AnalysisWorkspace />
    </main>

    <!-- Bottom log dock (VSCode-style, collapsible & resizable) -->
    <BottomDock
      ref="bottomDock"
      :logs="logs"
      :history="history"
      :active-history-id="activeHistoryId"
      @clear-logs="logStore.clearLogs"
      @select-history="workspace.selectHistory"
      @clear-history="workspace.clearHistory"
    />
  </div>
</template>

<style scoped>
.app { display: flex; flex-direction: column; height: 100vh; }
.layout { flex: 1; min-height: 0; display: grid; grid-template-columns: 290px 1fr; }
</style>
