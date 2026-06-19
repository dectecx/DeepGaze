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

const MODEL_INFO: Record<string, { label: string; desc: string; badge: string; accent: string }> = {
  I:    { label: 'DeepGaze I',    badge: 'Lite',     accent: '#64748b', desc: 'AlexNet 特徵提取，最快速輕量，適合快速原型測試。' },
  IIE:  { label: 'DeepGaze IIE',  badge: 'Standard', accent: '#3b82f6', desc: '4 骨幹神經網路融合，集成 120 個子模型，空間顯著性首選。' },
  III:  { label: 'DeepGaze III',  badge: 'Scanpath', accent: '#8b5cf6', desc: '時序眼動模型，預測「下一個注視點」。需提供歷史眼動座標。' },
  MSDB: { label: 'DeepGaze MSDB', badge: 'Latest',   accent: '#10b981', desc: 'CLIP + DINOv2，多尺度精準分析。需設定 pixel_per_dva。' },
}
const currentInfo = computed(() => MODEL_INFO[props.modelValue.model])

const showCalc = ref(false)
const calcW_px = ref(1920); const calcW_cm = ref(52.7); const calcDist = ref(60)
const calculatedDva = computed(() => {
  const ppCm = calcW_px.value / calcW_cm.value
  return +(ppCm * calcDist.value * Math.PI / 180).toFixed(1)
})
function applyDva() { set('pixel_per_dva', calculatedDva.value); showCalc.value = false }
</script>

<template>
  <section class="config-card">
    <div class="card-header">
      <span class="card-title">模型設定</span>
    </div>

    <!-- 模型選擇 -->
    <div class="field">
      <p class="field-label">選擇模型</p>
      <div class="model-grid">
        <button
          v-for="(info, key) in MODEL_INFO" :key="key"
          class="model-btn" :class="{ active: modelValue.model === key }"
          :style="modelValue.model === key ? `--m-accent: ${info.accent}` : ''"
          @click="set('model', key as ModelConfig['model'])"
        >
          <span class="model-badge" :style="`color: ${info.accent}`">{{ info.badge }}</span>
          <span class="model-name">{{ info.label }}</span>
        </button>
      </div>
      <div class="model-desc" :style="`border-left-color: ${currentInfo.accent}`">
        {{ currentInfo.desc }}
      </div>
    </div>

    <!-- 裝置 -->
    <div class="field">
      <p class="field-label">運算裝置</p>
      <div class="chip-group">
        <button :class="{ active: modelValue.device === 'cpu' }" @click="set('device', 'cpu')">CPU</button>
        <button
          :class="{ active: modelValue.device === 'cuda', faded: !hasCuda }"
          :disabled="!hasCuda"
          @click="hasCuda && set('device', 'cuda')"
          :title="hasCuda ? '' : '未偵測到 CUDA GPU'"
        >GPU · CUDA<span v-if="!hasCuda" class="unavail"> ✗</span></button>
      </div>
    </div>

    <!-- 縮放 -->
    <div class="field">
      <p class="field-label">長邊縮放 <span class="field-hint">節省記憶體</span></p>
      <div class="chip-group">
        <button :class="{ active: modelValue.resize === null }" @click="set('resize', null)">原始</button>
        <button v-for="v in [512, 768, 1024]" :key="v"
          :class="{ active: modelValue.resize === v }" @click="set('resize', v)">{{ v }}</button>
      </div>
    </div>

    <!-- DVA（MSDB） -->
    <transition name="slide">
      <div v-if="modelValue.model === 'MSDB'" class="field dva-field">
        <p class="field-label">
          Pixel / DVA
          <span class="field-hint">MIT1003 標準 = 35</span>
        </p>
        <div class="dva-row">
          <input type="number" min="5" max="200" step="0.5" class="dva-input"
            :value="modelValue.pixel_per_dva"
            @input="set('pixel_per_dva', parseFloat(($event.target as HTMLInputElement).value))" />
          <button class="btn-calc" @click="showCalc = !showCalc">
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
              <rect x="1" y="1" width="9" height="9" rx="1.5" stroke="currentColor" stroke-width="1.1"/>
              <path d="M3 3h2M6 3h2M3 5.5h2M6 5.5h2M3 8h2M6 8h2" stroke="currentColor" stroke-width="1" stroke-linecap="round"/>
            </svg>
            計算機
          </button>
        </div>

        <transition name="fade">
          <div v-if="showCalc" class="dva-calc">
            <div class="calc-section">
              <p class="calc-title">什麼是 Pixel / DVA？</p>
              <p class="calc-body"><strong>DVA（Degree of Visual Angle）</strong> 是人眼感知空間的角度單位。<br/>
              DeepGaze MSDB 使用此參數確保模型預測與真實眼動實驗條件一致。</p>
            </div>
            <div class="formula-wrap">
              <code>pixel_per_dva = (W<sub>px</sub> ÷ W<sub>cm</sub>) × D × (π ÷ 180)</code>
            </div>
            <div class="calc-section">
              <p class="calc-title">常見情境參考值</p>
              <table class="ref-table">
                <thead><tr><th>情境</th><th>解析度</th><th>距離</th><th>值</th></tr></thead>
                <tbody>
                  <tr class="hl"><td>MIT1003</td><td>1024px / 38cm</td><td>75cm</td><td>35</td></tr>
                  <tr><td>辦公室螢幕</td><td>1920px / 53cm</td><td>60cm</td><td>~38</td></tr>
                  <tr><td>設計師螢幕</td><td>2560px / 60cm</td><td>80cm</td><td>~59</td></tr>
                  <tr><td>13" 筆電</td><td>1920px / 29cm</td><td>50cm</td><td>~58</td></tr>
                  <tr><td>手機手持</td><td>1080px / 6.5cm</td><td>35cm</td><td>~102</td></tr>
                </tbody>
              </table>
            </div>
            <div class="calc-divider"></div>
            <div class="calc-section">
              <p class="calc-title">依規格計算</p>
              <div class="calc-grid">
                <label>螢幕寬（像素）</label>
                <input type="number" v-model.number="calcW_px" />
                <label>螢幕實體寬（cm）</label>
                <input type="number" v-model.number="calcW_cm" step="0.1" />
                <label>觀看距離（cm）</label>
                <input type="number" v-model.number="calcDist" />
              </div>
              <div class="calc-result">
                <span class="result-label">計算結果</span>
                <span class="result-val">{{ calculatedDva }}</span>
                <span class="result-unit">px / DVA</span>
                <button class="btn-apply" @click="applyDva">套用</button>
              </div>
            </div>
          </div>
        </transition>
      </div>
    </transition>
  </section>
</template>

<style scoped>
.config-card {
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 14px 14px;
  display: flex; flex-direction: column; gap: 14px;
  box-shadow: var(--shadow-card);
}
.card-header { display: flex; align-items: center; gap: 8px; }
.card-title {
  font-size: 10px; font-weight: 500; letter-spacing: 0.1em;
  text-transform: uppercase; color: var(--text-muted);
}

.field { display: flex; flex-direction: column; gap: 7px; }
.field-label { font-size: 11.5px; color: var(--text-secondary); display: flex; align-items: center; gap: 6px; }
.field-hint { font-size: 9.5px; color: var(--text-muted); }

/* 模型卡片 */
.model-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.model-btn {
  display: flex; flex-direction: column; align-items: flex-start;
  padding: 8px 9px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  cursor: pointer; transition: all 0.2s ease; text-align: left;
}
.model-btn:hover { background: var(--bg-elevated); border-color: var(--border-soft); }
.model-btn.active {
  background: rgba(var(--m-accent, 59, 130, 246), 0.08);
  border-color: color-mix(in srgb, var(--m-accent, #3b82f6) 35%, transparent);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--m-accent, #3b82f6) 20%, transparent) inset;
}
.model-badge {
  font-size: 9px; font-weight: 600;
  letter-spacing: 0.08em; text-transform: uppercase;
  margin-bottom: 2px; opacity: 0.8;
}
.model-name { font-size: 11px; color: var(--text-primary); font-weight: 400; }

.model-desc {
  font-size: 11px; color: var(--text-secondary); line-height: 1.6;
  padding: 7px 10px;
  background: var(--bg-surface);
  border-left: 2px solid var(--border-soft);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
}

/* Chip group */
.chip-group { display: flex; gap: 4px; flex-wrap: wrap; }
.chip-group button {
  font-size: 11px; padding: 4px 11px; border-radius: 20px;
  background: var(--bg-surface); border: 1px solid var(--border-faint);
  color: var(--text-muted); cursor: pointer; transition: all 0.2s ease;
  font-family: var(--font-body);
}
.chip-group button:hover:not(:disabled) { border-color: var(--border-soft); color: var(--text-secondary); }
.chip-group button.active {
  background: rgba(124,58,237,0.12); border-color: rgba(124,58,237,0.3);
  color: var(--text-accent);
}
.chip-group button.faded { opacity: 0.28; cursor: not-allowed; }
.unavail { color: var(--accent-rose); }

/* DVA */
.dva-row { display: flex; gap: 7px; align-items: center; }
.dva-input {
  width: 72px; padding: 5px 8px; border-radius: var(--radius-sm);
  background: var(--bg-elevated); border: 1px solid var(--border-soft);
  color: var(--text-primary); font-size: 12px; font-family: var(--font-mono);
}
.dva-input:focus { outline: none; border-color: var(--accent-violet); }
.btn-calc {
  display: flex; align-items: center; gap: 5px;
  font-size: 11px; padding: 5px 10px; border-radius: var(--radius-sm);
  background: var(--bg-surface); border: 1px solid var(--border-faint);
  color: var(--text-secondary); cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body);
}
.btn-calc:hover { background: var(--bg-elevated); border-color: var(--border-soft); color: var(--text-primary); }

/* 計算機面板 */
.dva-calc {
  border-radius: var(--radius-md);
  border: 1px solid var(--border-faint);
  background: var(--bg-inset);
  overflow: hidden;
  max-height: 440px; overflow-y: auto;
}
.calc-section { padding: 10px 12px; display: flex; flex-direction: column; gap: 5px; }
.calc-title {
  font-size: 9.5px; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase;
  color: var(--text-muted); margin-bottom: 2px;
}
.calc-body { font-size: 10.5px; color: var(--text-secondary); line-height: 1.6; }
.calc-body strong { color: var(--text-primary); }

.formula-wrap {
  padding: 8px 12px; background: var(--bg-inset-deep);
  border-top: 1px solid var(--border-faint);
  border-bottom: 1px solid var(--border-faint);
}
.formula-wrap code {
  font-family: var(--font-mono);
  font-size: 10px; color: #60a5fa; display: block; white-space: pre-wrap;
}

.ref-table { width: 100%; border-collapse: collapse; font-size: 10px; }
.ref-table th {
  color: var(--text-muted); font-weight: 500; padding: 3px 5px;
  border-bottom: 1px solid var(--border-faint); text-align: left; letter-spacing: 0.04em;
}
.ref-table td { color: var(--text-secondary); padding: 3px 5px; border-bottom: 1px solid var(--border-faint); }
.ref-table tr.hl td { color: var(--text-accent); font-weight: 500; }

.calc-divider { height: 1px; background: var(--border-faint); margin: 0; }

.calc-grid {
  display: grid; grid-template-columns: auto 1fr;
  gap: 5px 8px; align-items: center;
}
.calc-grid label { font-size: 10.5px; color: var(--text-muted); }
.calc-grid input {
  padding: 4px 7px; border-radius: var(--radius-sm);
  background: var(--bg-elevated); border: 1px solid var(--border-faint);
  color: var(--text-primary); font-size: 11px; font-family: var(--font-mono);
}
.calc-grid input:focus { outline: none; border-color: var(--accent-violet); }

.calc-result {
  margin-top: 9px; padding: 8px 10px;
  background: rgba(124,58,237,0.07);
  border: 1px solid rgba(124,58,237,0.15);
  border-radius: var(--radius-sm);
  display: flex; align-items: center; gap: 7px;
}
.result-label { font-size: 10px; color: var(--text-muted); }
.result-val { font-family: var(--font-mono); font-size: 18px; font-weight: 500; color: var(--text-accent); }
.result-unit { font-size: 10px; color: var(--text-muted); flex: 1; }
.btn-apply {
  font-size: 11px; padding: 4px 12px; border-radius: var(--radius-sm);
  background: rgba(167,139,250,0.15); border: 1px solid rgba(167,139,250,0.25);
  color: var(--text-accent); cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body);
}
.btn-apply:hover { background: rgba(167,139,250,0.25); }

/* Transitions */
.slide-enter-active { transition: all 0.3s ease; }
.slide-leave-active { transition: all 0.2s ease; }
.slide-enter-from, .slide-leave-to { opacity: 0; transform: translateY(-8px); }
.fade-enter-active { transition: all 0.25s ease; }
.fade-leave-active { transition: all 0.15s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(-5px); }
</style>
