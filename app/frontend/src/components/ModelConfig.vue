<script setup lang="ts">
import { ref, computed } from 'vue'

export interface ModelConfig {
  model: 'I' | 'IIE' | 'III' | 'MSDB'
  device: 'cpu' | 'cuda'
  resize: number | null
  pixel_per_dva: number
}

const props = defineProps<{ modelValue: ModelConfig; hasCuda: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [v: ModelConfig] }>()

function set<K extends keyof ModelConfig>(key: K, val: ModelConfig[K]) {
  emit('update:modelValue', { ...props.modelValue, [key]: val })
}

// ── 模型描述 ──────────────────────────────────────────────
const MODEL_INFO: Record<string, { label: string; desc: string; color: string; badge: string }> = {
  I:    { label: 'DeepGaze I',    color: '#6b7280', badge: '輕量',    desc: 'AlexNet 特徵提取，最快速輕量，適合快速原型測試。' },
  IIE:  { label: 'DeepGaze IIE',  color: '#2563eb', badge: '推薦',    desc: '4 骨幹神經網路融合（ResNeXt / DenseNet / EfficientNet / ShapeNet），集成 120 個子模型，空間顯著性首選。' },
  III:  { label: 'DeepGaze III',  color: '#7c3aed', badge: '掃視路徑', desc: '時序眼動模型，預測「下一個注視點」，需要在圖片上提供歷史眼動座標（左鍵點擊）。' },
  MSDB: { label: 'DeepGaze MSDB', color: '#059669', badge: 'ICCV 2025', desc: 'CLIP + DINOv2，多尺度處理，最新最準確。需設定 pixel_per_dva（每視角度像素數）。' },
}

const currentInfo = computed(() => MODEL_INFO[props.modelValue.model])

// ── pixel_per_dva 計算器 ──────────────────────────────────
const showCalc = ref(false)
const calcW_px = ref(1920)
const calcW_cm = ref(52.7)
const calcDist = ref(60)
const calculatedDva = computed(() => {
  const ppCm = calcW_px.value / calcW_cm.value
  const rad = Math.PI / 180
  return +(ppCm * calcDist.value * rad).toFixed(1)
})
function applyDva() {
  set('pixel_per_dva', calculatedDva.value)
  showCalc.value = false
}
</script>

<template>
  <section class="config-card">
    <h3 class="section-title">模型設定</h3>

    <!-- 模型選擇 -->
    <div class="field">
      <label>選擇模型</label>
      <div class="model-grid">
        <button
          v-for="(info, key) in MODEL_INFO"
          :key="key"
          class="model-btn"
          :class="{ active: modelValue.model === key }"
          :style="modelValue.model === key ? `border-color: ${info.color}; background: ${info.color}18` : ''"
          @click="set('model', key as ModelConfig['model'])"
        >
          <span class="model-badge" :style="`background: ${info.color}22; color: ${info.color}`">
            {{ info.badge }}
          </span>
          <span class="model-name">{{ info.label }}</span>
        </button>
      </div>

      <!-- 說明文字 -->
      <div class="model-desc" :style="`border-left-color: ${currentInfo.color}`">
        {{ currentInfo.desc }}
      </div>
    </div>

    <!-- 裝置 -->
    <div class="field row">
      <label>運算裝置</label>
      <div class="toggle-group">
        <button :class="{ on: modelValue.device === 'cpu' }" @click="set('device', 'cpu')">CPU</button>
        <button
          :class="{ on: modelValue.device === 'cuda', disabled: !hasCuda }"
          :disabled="!hasCuda"
          @click="hasCuda && set('device', 'cuda')"
          :title="hasCuda ? '' : '未偵測到 CUDA GPU'"
        >
          GPU (CUDA){{ !hasCuda ? ' ✗' : '' }}
        </button>
      </div>
    </div>

    <!-- 縮放 -->
    <div class="field row">
      <label>長邊縮放 <span class="hint">（節省記憶體）</span></label>
      <div class="toggle-group">
        <button :class="{ on: modelValue.resize === null }" @click="set('resize', null)">不縮放</button>
        <button v-for="v in [512, 768, 1024]" :key="v"
          :class="{ on: modelValue.resize === v }" @click="set('resize', v)">{{ v }}px</button>
      </div>
    </div>

    <!-- pixel_per_dva（MSDB 專用） -->
    <transition name="fade">
      <div v-if="modelValue.model === 'MSDB'" class="field">
        <label>
          Pixel / DVA
          <span class="hint">（每視角度像素數，MIT1003 標準 = 35）</span>
        </label>
        <div class="dva-row">
          <input
            type="number" min="5" max="200" step="0.5"
            :value="modelValue.pixel_per_dva"
            @input="set('pixel_per_dva', parseFloat(($event.target as HTMLInputElement).value))"
            class="dva-input"
          />
          <button class="btn-calc" @click="showCalc = !showCalc">
            {{ showCalc ? '關閉計算機' : '📐 計算' }}
          </button>
        </div>

        <!-- DVA 計算機 -->
        <transition name="fade">
          <div v-if="showCalc" class="dva-calc">

            <!-- 原理說明 -->
            <div class="dva-explain">
              <p class="calc-section-title">什麼是 Pixel / DVA？</p>
              <p class="calc-body">
                <strong>DVA（Degree of Visual Angle，視角度）</strong> 是人眼感知空間的單位。
                「1 度視角」在螢幕上佔幾個像素，取決於螢幕尺寸與觀看距離，統稱為 <strong>pixel_per_dva</strong>。
              </p>
              <p class="calc-body">
                DeepGaze MSDB 使用此參數將圖片縮放至人眼實際感知的多個空間頻率尺度，
                確保模型預測與真實眼動實驗條件一致。
              </p>

              <p class="calc-section-title" style="margin-top:10px">計算公式</p>
              <div class="formula-box">
                <code>pixel_per_dva = (螢幕寬px ÷ 螢幕實體寬cm) × 觀看距離cm × (π ÷ 180)</code>
              </div>
              <p class="calc-body" style="margin-top:6px">
                其中 π÷180 ≈ 0.01745，是將 1 度角轉換為弧度再換算成公分的係數。
              </p>

              <p class="calc-section-title" style="margin-top:10px">常見情境參考值</p>
              <table class="ref-table">
                <thead>
                  <tr><th>情境</th><th>螢幕</th><th>距離</th><th>px/DVA</th></tr>
                </thead>
                <tbody>
                  <tr class="highlight"><td>MIT1003 標準</td><td>1024px / 38cm</td><td>75 cm</td><td>35</td></tr>
                  <tr><td>一般辦公室螢幕</td><td>1920px / 53cm</td><td>60 cm</td><td>~38</td></tr>
                  <tr><td>設計師大螢幕</td><td>2560px / 60cm</td><td>80 cm</td><td>~59</td></tr>
                  <tr><td>13" 筆電</td><td>1920px / 29cm</td><td>50 cm</td><td>~58</td></tr>
                  <tr><td>手機（手持）</td><td>1080px / 6.5cm</td><td>35 cm</td><td>~102</td></tr>
                </tbody>
              </table>
              <p class="calc-body" style="margin-top:6px">
                💡 不知道拍攝設備規格時，使用 <strong>35</strong> 是合理的通用預設值。
              </p>
            </div>

            <hr class="calc-divider" />

            <!-- 計算機 -->
            <p class="calc-section-title">依螢幕規格計算</p>
            <div class="calc-grid">
              <label>螢幕寬（像素）</label>
              <input type="number" v-model.number="calcW_px" />
              <label>螢幕實體寬（cm）</label>
              <input type="number" v-model.number="calcW_cm" step="0.1" />
              <label>觀看距離（cm）</label>
              <input type="number" v-model.number="calcDist" />
            </div>
            <div class="calc-result">
              計算結果：<strong>{{ calculatedDva }}</strong> px/DVA
              <button class="btn-apply" @click="applyDva">套用</button>
            </div>
          </div>
        </transition>
      </div>
    </transition>
  </section>
</template>

<style scoped>
.config-card {
  background: #1e1e2e;
  border-radius: 12px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.section-title {
  font-size: 13px;
  font-weight: 700;
  color: #a0a0c0;
  text-transform: uppercase;
  letter-spacing: .06em;
  margin: 0;
}
.field { display: flex; flex-direction: column; gap: 6px; }
.field.row { flex-direction: row; align-items: center; gap: 12px; }
.field.row label { min-width: 100px; }
label { font-size: 13px; color: #c0c0d8; }
.hint { font-size: 11px; color: #666; }

/* 模型格 */
.model-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.model-btn {
  display: flex; flex-direction: column; align-items: flex-start;
  padding: 8px 10px; border-radius: 8px;
  background: #2a2a3a; border: 1.5px solid #3a3a5a;
  cursor: pointer; transition: all .15s; text-align: left;
}
.model-btn:hover { background: #2e2e45; }
.model-btn.active { background: #1a1a2e; }
.model-badge {
  font-size: 10px; font-weight: 700; padding: 1px 6px;
  border-radius: 4px; margin-bottom: 3px;
}
.model-name { font-size: 12px; color: #e0e0f0; font-weight: 600; }
.model-desc {
  font-size: 12px; color: #9090b0; line-height: 1.5;
  padding: 8px 10px; background: #151520;
  border-left: 3px solid #444; border-radius: 4px;
}

/* 切換按鈕 */
.toggle-group { display: flex; gap: 4px; flex-wrap: wrap; }
.toggle-group button {
  font-size: 12px; padding: 4px 10px; border-radius: 6px;
  background: #2a2a3a; border: 1px solid #3a3a5a;
  color: #a0a0c0; cursor: pointer; transition: all .15s;
}
.toggle-group button.on {
  background: #3b4fd8; border-color: #3b4fd8; color: #fff; font-weight: 600;
}
.toggle-group button.disabled { opacity: .4; cursor: not-allowed; }

/* pixel_per_dva */
.dva-row { display: flex; gap: 8px; align-items: center; }
.dva-input {
  width: 80px; padding: 4px 8px; border-radius: 6px;
  background: #151520; border: 1px solid #3a3a5a; color: #e0e0f0; font-size: 13px;
}
.btn-calc {
  font-size: 12px; padding: 4px 10px; border-radius: 6px;
  background: #2a2a3a; border: 1px solid #3a3a5a; color: #a0a0c0; cursor: pointer;
}
.btn-calc:hover { background: #333350; }

/* 計算機展開面板 */
.dva-calc {
  background: #151520; border-radius: 8px; padding: 14px 14px;
  border: 1px solid #2a2a4a; display: flex; flex-direction: column; gap: 0;
  max-height: 480px; overflow-y: auto;
}
.dva-calc::-webkit-scrollbar { width: 3px; }
.dva-calc::-webkit-scrollbar-thumb { background: #2a2a4a; border-radius: 2px; }

/* 說明區塊 */
.dva-explain { display: flex; flex-direction: column; gap: 4px; }
.calc-section-title {
  font-size: 10px; font-weight: 700; color: #505075;
  text-transform: uppercase; letter-spacing: .06em; margin: 0 0 4px;
}
.calc-body { font-size: 11px; color: #70708a; line-height: 1.6; margin: 2px 0; }
.calc-body strong { color: #9090b8; }

.formula-box {
  background: #0a0a18; border: 1px solid #252540;
  border-radius: 6px; padding: 7px 10px; margin: 4px 0;
}
.formula-box code {
  font-family: 'Cascadia Code', Consolas, monospace;
  font-size: 10.5px; color: #7dd3fc; white-space: pre-wrap; word-break: break-all;
}

.ref-table { width: 100%; border-collapse: collapse; font-size: 10.5px; margin-top: 4px; }
.ref-table th {
  color: #404060; font-weight: 600; padding: 3px 6px;
  border-bottom: 1px solid #202035; text-align: left;
}
.ref-table td { color: #70708a; padding: 3px 6px; border-bottom: 1px solid #181825; }
.ref-table tr.highlight td { color: #90c8ff; background: #0a1022; font-weight: 600; }

.calc-divider { border: none; border-top: 1px solid #222235; margin: 12px 0 10px; }

/* 輸入區 */
.calc-grid {
  display: grid; grid-template-columns: auto 1fr; gap: 6px 10px; align-items: center;
}
.calc-grid label { font-size: 12px; color: #9090b0; }
.calc-grid input {
  padding: 3px 7px; border-radius: 5px;
  background: #1e1e30; border: 1px solid #3a3a5a; color: #e0e0f0; font-size: 12px;
}
.calc-result {
  margin-top: 10px; font-size: 13px; color: #c0c0d8;
  display: flex; align-items: center; gap: 10px;
}
.calc-result strong { color: #7dd3fc; font-size: 16px; }
.btn-apply {
  font-size: 12px; padding: 3px 10px; border-radius: 5px;
  background: #2563eb; border: none; color: #fff; cursor: pointer;
}
.btn-apply:hover { background: #1d4ed8; }
.fade-enter-active, .fade-leave-active { transition: opacity .2s, transform .2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(-4px); }
</style>
