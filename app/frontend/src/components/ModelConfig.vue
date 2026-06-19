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
            <p class="calc-title">依螢幕規格計算</p>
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
            <p class="calc-hint">
              不確定可直接使用預設 <strong>35</strong>（MIT1003 一般螢幕標準）
            </p>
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

/* 計算機 */
.dva-calc {
  background: #151520; border-radius: 8px; padding: 12px 14px;
  border: 1px solid #2a2a4a;
}
.calc-title { font-size: 12px; color: #8080a0; margin: 0 0 8px; }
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
.calc-hint { font-size: 11px; color: #6060808; margin: 6px 0 0; color: #666; }
.fade-enter-active, .fade-leave-active { transition: opacity .2s, transform .2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(-4px); }
</style>
