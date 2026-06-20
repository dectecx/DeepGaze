<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { cleanupUploads, getUploadsStatus, getErrorMessage, type UploadsStatus } from '../api/deepgaze'

const props = defineProps<{ onLog?: (text: string, level?: 'info' | 'warn' | 'error') => void }>()
const emit = defineEmits<{ refreshed: [status: UploadsStatus] }>()

const status = ref<UploadsStatus | null>(null)
const cleanupMinutes = ref(60)
const cleaning = ref(false)

const usageLabel = computed(() => {
  if (!status.value) return '—'
  const mb = (status.value.total_bytes / (1024 * 1024)).toFixed(1)
  return `${mb} / ${status.value.max_total_mb} MB`
})

const autoCleanupNote = computed(() => {
  if (!status.value) return ''
  const ttlHours = status.value.upload_ttl_hours
  const ttlLabel = Number.isInteger(ttlHours) ? `${ttlHours}h` : `${ttlHours.toFixed(1)}h`
  const intervalSec = status.value.upload_cleanup_interval_seconds
  let intervalLabel: string
  if (intervalSec >= 3600 && intervalSec % 3600 === 0) {
    const hours = intervalSec / 3600
    intervalLabel = hours === 1 ? 'hourly' : `every ${hours}h`
  } else {
    intervalLabel = `every ${Math.max(1, Math.round(intervalSec / 60))} min`
  }
  return `Background cleanup runs ${intervalLabel} and removes files older than ${ttlLabel}.`
})

async function refresh() {
  try {
    status.value = await getUploadsStatus()
    emit('refreshed', status.value)
  } catch {
    props.onLog?.('[Error] Failed to load upload storage status', 'error')
  }
}

async function runCleanup() {
  if (cleaning.value) return
  cleaning.value = true
  const mins = cleanupMinutes.value
  props.onLog?.(
    mins <= 0
      ? '[Cleanup] Deleting all uploads...'
      : `[Cleanup] Deleting uploads older than ${mins} min...`,
  )
  try {
    await cleanupUploads(mins)
    // Refresh our own panel immediately (covers a dropped WebSocket); the result
    // log + cross-session refresh are driven by the broadcast `uploads_changed`
    // event (App.vue), so every session stays in sync without a duplicate log.
    await refresh()
  } catch (e: unknown) {
    props.onLog?.(`[Error] Cleanup failed: ${getErrorMessage(e)}`, 'error')
  } finally {
    cleaning.value = false
  }
}

onMounted(refresh)

defineExpose({ refresh, status })
</script>

<template>
  <section v-if="status" class="storage-card">
    <div class="storage-header">
      <span class="storage-title">Upload Storage</span>
      <span class="storage-usage">{{ usageLabel }}</span>
    </div>
    <div class="usage-bar">
      <div class="usage-fill" :style="{ width: `${Math.min(status.usage_percent, 100)}%` }" :class="{ warn: status.usage_percent >= 80 }" />
    </div>
    <p class="storage-meta">
      {{ status.file_count }} file(s) · max {{ status.max_file_mb }} MB/file · batch ≤ {{ status.batch_max_files }}
    </p>

    <div class="cleanup-section">
      <p class="cleanup-section-title">Manual cleanup</p>
      <div class="cleanup-action">
        <label class="cleanup-age">
          <span class="cleanup-age-text">Delete uploads older than</span>
          <span class="cleanup-age-field">
            <input
              type="number" min="0" step="1" class="cleanup-input"
              v-model.number="cleanupMinutes"
              title="0 = delete all uploads"
            />
            <span class="cleanup-age-unit">min</span>
          </span>
        </label>
        <button
          class="btn-delete-now"
          type="button"
          :disabled="cleaning"
          :title="cleanupMinutes <= 0 ? 'Delete all uploads now' : `Delete uploads older than ${cleanupMinutes} min now`"
          @click="runCleanup"
        >
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true">
            <path d="M2.5 3.5h6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
            <path d="M4.2 3.5V2.8a.8.8 0 01.8-.8h1a.8.8 0 01.8.8v.7" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
            <path d="M3.2 3.5l.4 5.2a.8.8 0 00.8.7h2.2a.8.8 0 00.8-.7l.4-5.2" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>
          </svg>
          <span>{{ cleaning ? 'Deleting…' : 'Delete now' }}</span>
        </button>
      </div>
      <p class="cleanup-hint">Runs immediately when clicked · set to 0 to delete all uploads</p>
      <p class="auto-cleanup-note">{{ autoCleanupNote }}</p>
    </div>
  </section>
</template>

<style scoped>
.storage-card {
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 12px 14px;
  display: flex; flex-direction: column; gap: 8px;
  box-shadow: var(--shadow-card);
}
.storage-header {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
}
.storage-title {
  font-size: 10px; font-weight: 500; letter-spacing: 0.1em;
  text-transform: uppercase; color: var(--text-muted);
}
.storage-usage {
  font-family: var(--font-mono); font-size: 10px; color: var(--text-secondary);
}
.usage-bar {
  height: 4px; border-radius: 2px;
  background: var(--bg-inset); overflow: hidden;
}
.usage-fill {
  height: 100%; border-radius: 2px;
  background: linear-gradient(90deg, #4c3fb0, #7c3aed);
  transition: width 0.3s ease;
}
.usage-fill.warn { background: linear-gradient(90deg, #b45309, #f59e0b); }

.storage-meta { font-size: 10px; color: var(--text-muted); line-height: 1.4; }

.cleanup-section {
  margin-top: 2px;
  padding-top: 10px;
  border-top: 1px solid var(--border-faint);
  display: flex; flex-direction: column; gap: 8px;
}
.cleanup-section-title {
  font-size: 10px; font-weight: 500; letter-spacing: 0.08em;
  text-transform: uppercase; color: var(--text-secondary);
}
.cleanup-action { display: flex; gap: 8px; align-items: flex-end; }
.cleanup-age {
  flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px;
}
.cleanup-age-text { font-size: 10px; color: var(--text-muted); line-height: 1.3; }
.cleanup-age-field { display: flex; align-items: center; gap: 6px; }
.cleanup-input {
  flex: 1; min-width: 0; height: 30px; box-sizing: border-box;
  padding: 0 8px; border-radius: var(--radius-sm);
  background: var(--bg-elevated); border: 1px solid var(--border-soft);
  color: var(--text-primary); font-size: 12px; font-family: var(--font-mono);
}
.cleanup-input:focus { outline: none; border-color: var(--accent-violet); }
.cleanup-age-unit {
  font-size: 10px; color: var(--text-muted); white-space: nowrap;
}
.btn-delete-now {
  height: 30px; box-sizing: border-box;
  display: inline-flex; align-items: center; gap: 5px;
  padding: 0 10px; border-radius: var(--radius-sm);
  color: var(--accent-rose);
  border: 1px solid rgba(244,63,94,0.28);
  background: rgba(244,63,94,0.08);
  cursor: pointer; transition: all 0.2s;
  font-family: var(--font-body); font-size: 11px; white-space: nowrap;
}
.btn-delete-now span { line-height: 1; }
.btn-delete-now:hover:not(:disabled) {
  color: #fb7185;
  border-color: rgba(244,63,94,0.42);
  background: rgba(244,63,94,0.14);
}
.btn-delete-now:disabled { opacity: 0.45; cursor: not-allowed; }
.cleanup-hint { font-size: 9.5px; color: var(--text-muted); line-height: 1.4; }
.auto-cleanup-note {
  font-size: 9.5px; color: var(--text-muted); line-height: 1.4;
  padding: 6px 8px; border-radius: var(--radius-sm);
  background: rgba(255,255,255,0.02); border: 1px solid var(--border-faint);
}
</style>
