<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import ImageCanvas from './components/ImageCanvas.vue'
import type { Fixation } from './components/ImageCanvas.vue'
import ModelConfig from './components/ModelConfig.vue'
import type { ModelConfig as ModelConfigType } from './components/ModelConfig.vue'
import LogViewer from './components/LogViewer.vue'
import { useLogSocket } from './composables/useLogSocket'

const API = 'http://localhost:8000'

// ── Log WebSocket ──────────────────────────────────────────
const { logs, connected, addLog, clearLogs } = useLogSocket('ws://localhost:8000/ws/log')

// ── 模型設定 ──────────────────────────────────────────────
const config = ref<ModelConfigType>({
  model: 'IIE',
  device: 'cpu',
  resize: 1024,
  pixel_per_dva: 35.0,
})

// ── GPU 偵測（從後端查詢） ────────────────────────────────
const hasCuda = ref(false)
onMounted(async () => {
  try {
    const { data } = await axios.get(`${API}/api/system`)
    hasCuda.value = data.cuda_available
    if (data.cuda_available) addLog('[系統] 偵測到 CUDA GPU，可切換至 GPU 加速')
    else addLog('[系統] 未偵測到 CUDA GPU，使用 CPU 模式')
  } catch {
    addLog('[系統] 後端連線中...', 'warn')
  }
})

// ── 上傳圖片狀態 ──────────────────────────────────────────
const fileId = ref('')
const imageSrc = ref('')
const imageW = ref(0)
const imageH = ref(0)
const imageFilename = ref('')

// ── 推論結果 ──────────────────────────────────────────────
const saliencySrc = ref('')
const inferredW = ref(0)
const inferredH = ref(0)

// ── 眼動點（III 專用） ────────────────────────────────────
const fixations = ref<Fixation[]>([])

// ── UI 狀態 ──────────────────────────────────────────────
const loading = ref(false)
const isDraggingOver = ref(false)
const viewTab = ref<'original' | 'saliency'>('original')

const canInfer = computed(() => fileId.value !== '' && !loading.value)
const displayW = computed(() => viewTab.value === 'saliency' && inferredW.value ? inferredW.value : imageW.value)
const displayH = computed(() => viewTab.value === 'saliency' && inferredH.value ? inferredH.value : imageH.value)

// ── 上傳處理 ──────────────────────────────────────────────
async function handleFile(file: File) {
  const form = new FormData()
  form.append('file', file)
  addLog(`[上傳] ${file.name}`)
  try {
    const { data } = await axios.post(`${API}/api/upload`, form)
    fileId.value = data.file_id
    imageSrc.value = data.preview
    imageW.value = data.width
    imageH.value = data.height
    imageFilename.value = data.filename
    saliencySrc.value = ''
    fixations.value = []
    viewTab.value = 'original'
    addLog(`[完成] 圖片載入：${data.width}×${data.height}`)
  } catch (e: any) {
    addLog(`[錯誤] 上傳失敗：${e.message}`, 'error')
  }
}

function onFileInput(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) handleFile(f)
}

function onDrop(e: DragEvent) {
  isDraggingOver.value = false
  const f = e.dataTransfer?.files?.[0]
  if (f) handleFile(f)
}

// ── 推論 ──────────────────────────────────────────────────
async function runInfer() {
  if (!canInfer.value) return
  loading.value = true
  saliencySrc.value = ''
  addLog(`[推論] 開始，模型：DeepGaze${config.value.model}`)

  try {
    const payload: Record<string, unknown> = {
      file_id: fileId.value,
      model: config.value.model,
      device: config.value.device,
      resize: config.value.resize,
      pixel_per_dva: config.value.pixel_per_dva,
    }
    if (config.value.model === 'III') {
      payload.fixations = fixations.value
    }

    const { data } = await axios.post(`${API}/api/infer`, payload)
    saliencySrc.value = data.saliency
    inferredW.value = data.width
    inferredH.value = data.height
    viewTab.value = 'saliency'
    addLog('[完成] 顯著圖已產生')
  } catch (e: any) {
    addLog(`[錯誤] ${e.response?.data?.error ?? e.message}`, 'error')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="app">
    <!-- 頂部導覽 -->
    <header class="topbar">
      <div class="topbar-brand">
        <span class="brand-icon">👁</span>
        <span class="brand-name">DeepGaze UI</span>
        <span class="brand-sub">視覺顯著性分析工具</span>
      </div>
      <div class="topbar-status">
        <span class="ws-dot" :class="connected ? 'on' : 'off'" />
        <span class="ws-label">{{ connected ? '後端已連線' : '等待後端...' }}</span>
      </div>
    </header>

    <main class="layout">
      <!-- 左側面板：sidebar 只負責捲軸，sidebar-inner 撐開自然高度 -->
      <aside class="sidebar">
        <div class="sidebar-inner">
          <!-- 上傳區 -->
          <div
            class="upload-zone"
            :class="{ over: isDraggingOver }"
            @dragover.prevent="isDraggingOver = true"
            @dragleave="isDraggingOver = false"
            @drop.prevent="onDrop"
            @click="($refs.fileInput as HTMLInputElement).click()"
          >
            <input ref="fileInput" type="file" accept="image/*" hidden @change="onFileInput" />
            <template v-if="!imageSrc">
              <div class="upload-icon">🖼</div>
              <p class="upload-text">點擊或拖曳上傳圖片</p>
              <p class="upload-hint">JPG / PNG / BMP / WEBP</p>
            </template>
            <template v-else>
              <img :src="imageSrc" class="upload-thumb" />
              <p class="upload-filename">{{ imageFilename }}</p>
              <p class="upload-hint">{{ imageW }} × {{ imageH }} px</p>
            </template>
          </div>

          <!-- 模型設定 -->
          <ModelConfig v-model="config" :has-cuda="hasCuda" />

          <!-- DeepGaze III 提示 -->
          <div v-if="config.model === 'III'" class="info-box purple">
            <p class="info-title">眼動路徑模式</p>
            <p class="info-body">
              在右側圖片上<strong>左鍵點擊</strong>新增注視點，<strong>右鍵</strong>刪除，<strong>拖曳</strong>移動。
              模型會根據你的路徑預測下一個注視位置。
            </p>
            <p class="info-body" v-if="fixations.length > 0">
              已標記 <strong>{{ fixations.length }}</strong> 個注視點
            </p>
          </div>

          <!-- 執行按鈕 -->
          <button class="btn-run" :disabled="!canInfer" @click="runInfer">
            <span v-if="loading" class="spinner" />
            <span v-else>▶ 開始分析</span>
          </button>

          <!-- Log -->
          <LogViewer :logs="logs" @clear="clearLogs" />
        </div>
      </aside>

      <!-- 主工作區 -->
      <section class="workspace">
        <!-- Tab 切換 -->
        <div v-if="imageSrc" class="view-tabs">
          <button :class="{ active: viewTab === 'original' }" @click="viewTab = 'original'">
            原始圖片
          </button>
          <button
            :class="{ active: viewTab === 'saliency' }"
            :disabled="!saliencySrc"
            @click="saliencySrc && (viewTab = 'saliency')"
          >
            顯著圖疊加
          </button>
        </div>

        <!-- 空狀態 -->
        <div v-if="!imageSrc" class="empty-state">
          <div class="empty-icon">🎯</div>
          <p>請從左側上傳圖片開始分析</p>
        </div>

        <!-- Canvas -->
        <ImageCanvas
          v-else
          :image-src="imageSrc"
          :saliency-src="viewTab === 'saliency' ? saliencySrc : ''"
          :width="displayW"
          :height="displayH"
          :model-name="config.model"
          :fixations="fixations"
          @update:fixations="fixations = $event"
        />

        <!-- 載入遮罩 -->
        <div v-if="loading" class="loading-overlay">
          <div class="loading-spinner" />
          <p>推論中，請稍候...</p>
        </div>
      </section>
    </main>
  </div>
</template>

<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { background: #0a0a12; color: #e0e0f0; font-family: system-ui, sans-serif; }
button { font-family: inherit; }
input { font-family: inherit; }
</style>

<style scoped>
/* ── 整體框架 ── */
.app {
  display: flex;
  flex-direction: column;
  height: 100vh;          /* 鎖定視窗高度 */
}

/* 頂部 */
.topbar {
  flex-shrink: 0;         /* 頂部不壓縮 */
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 20px; height: 52px;
  background: #12121e; border-bottom: 1px solid #2a2a3a;
}
.topbar-brand { display: flex; align-items: center; gap: 10px; }
.brand-icon { font-size: 20px; }
.brand-name { font-size: 16px; font-weight: 700; color: #e0e0f8; }
.brand-sub { font-size: 12px; color: #50508a; }
.topbar-status { display: flex; align-items: center; gap: 6px; }
.ws-dot { width: 8px; height: 8px; border-radius: 50%; }
.ws-dot.on { background: #22c55e; box-shadow: 0 0 6px #22c55e; }
.ws-dot.off { background: #ef4444; }
.ws-label { font-size: 12px; color: #606090; }

/* ── 主版面：剩餘高度，兩欄各自捲動 ── */
.layout {
  flex: 1;                /* 佔滿 topbar 以下的所有空間 */
  min-height: 0;          /* ★ 關鍵：允許 flex 子元素被壓縮，捲軸才能出現 */
  display: grid;
  grid-template-columns: 320px 1fr;
  overflow: hidden;
}

/* 側欄：只負責捲軸容器 */
.sidebar {
  min-height: 0;
  overflow-y: auto;
  background: #0f0f1a;
  border-right: 1px solid #1e1e2e;
}
.sidebar::-webkit-scrollbar { width: 4px; }
.sidebar::-webkit-scrollbar-thumb { background: #2a2a4a; border-radius: 2px; }

/* 內層：自然高度堆疊，撐開讓 sidebar 產生捲軸 */
.sidebar-inner {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 12px;
}

/* 上傳 */
.upload-zone {
  flex-shrink: 0;
  border: 1.5px dashed #2a2a4a; border-radius: 10px;
  padding: 16px; text-align: center; cursor: pointer;
  transition: all .15s; background: #12121e;
  min-height: 100px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 4px;
}
.upload-zone:hover, .upload-zone.over { border-color: #3b4fd8; background: #1a1a30; }
.upload-icon { font-size: 28px; }
.upload-text { font-size: 13px; color: #8080a0; }
.upload-hint { font-size: 11px; color: #4a4a6a; }
.upload-thumb { width: 100%; max-height: 120px; object-fit: contain; border-radius: 6px; }
.upload-filename { font-size: 12px; color: #a0a0c0; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 資訊框 */
.info-box { flex-shrink: 0; border-radius: 8px; padding: 10px 12px; border: 1px solid; }
.info-box.purple { background: #1a1030; border-color: #4a2a7a; }
.info-title { font-size: 12px; font-weight: 700; color: #b090e0; margin-bottom: 4px; }
.info-body { font-size: 12px; color: #9080b0; line-height: 1.5; }
.info-body strong { color: #c0a0f0; }

/* 執行按鈕 */
.btn-run {
  flex-shrink: 0;
  width: 100%; padding: 12px; border-radius: 10px;
  background: linear-gradient(135deg, #2563eb, #7c3aed);
  border: none; color: #fff; font-size: 15px; font-weight: 700;
  cursor: pointer; transition: opacity .15s;
  display: flex; align-items: center; justify-content: center; gap: 8px;
}
.btn-run:hover:not(:disabled) { opacity: .9; }
.btn-run:disabled { opacity: .4; cursor: not-allowed; }
.spinner {
  width: 16px; height: 16px;
  border: 2px solid rgba(255,255,255,.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin .7s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* 工作區 */
.workspace {
  min-height: 0;          /* ★ grid 子元素 */
  overflow-y: auto;
  display: flex; flex-direction: column;
  padding: 16px;
  position: relative;
  background: #0a0a12;
}
.workspace::-webkit-scrollbar { width: 4px; }
.workspace::-webkit-scrollbar-thumb { background: #2a2a4a; border-radius: 2px; }

.view-tabs { display: flex; gap: 4px; margin-bottom: 12px; flex-shrink: 0; }
.view-tabs button {
  font-size: 13px; padding: 6px 16px; border-radius: 8px;
  background: #1a1a28; border: 1px solid #2a2a3a; color: #8080a0; cursor: pointer;
}
.view-tabs button.active {
  background: #1e1e3a; border-color: #3b4fd8; color: #a0b0ff; font-weight: 600;
}
.view-tabs button:disabled { opacity: .4; cursor: not-allowed; }

.empty-state {
  flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
  color: #2a2a4a;
}
.empty-icon { font-size: 48px; }
.empty-state p { font-size: 14px; }

/* 載入遮罩 */
.loading-overlay {
  position: absolute; inset: 0;
  background: rgba(10,10,18,.75);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 14px;
  backdrop-filter: blur(2px);
}
.loading-spinner {
  width: 40px; height: 40px;
  border: 3px solid rgba(255,255,255,.15);
  border-top-color: #3b4fd8;
  border-radius: 50%;
  animation: spin .8s linear infinite;
}
.loading-overlay p { color: #8080c0; font-size: 14px; }
</style>
