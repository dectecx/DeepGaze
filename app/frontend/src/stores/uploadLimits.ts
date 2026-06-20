import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getUploadsStatus, type UploadsStatus } from '../api/deepgaze'

/**
 * Upload quota state (per-file / total size caps and batch count) plus
 * pre-upload validation. This is the single source of truth for upload status:
 * the sidebar tooltip, the storage panel, and the workspace upload flow all read
 * `uploadLimits`. `validateFiles` takes the current queue length so it stays
 * decoupled from batch state.
 */
export const useUploadLimitsStore = defineStore('uploadLimits', () => {
  const uploadLimits = ref<UploadsStatus | null>(null)

  const batchInfoTooltip = computed(() => {
    const limits = uploadLimits.value
    const maxFiles = limits?.batch_max_files ?? 20
    const maxMb = limits?.max_file_mb ?? '—'
    return [
      'Batch: select multiple files (Ctrl/Shift+click) or drag several images at once.',
      `Up to ${maxFiles} images per batch · max ${maxMb} MB/file`,
    ].join('\n')
  })

  async function loadUploadLimits() {
    try {
      uploadLimits.value = await getUploadsStatus()
    } catch { /* backend may be starting */ }
  }

  function validateFiles(files: File[], queueCount: number): string | null {
    const limits = uploadLimits.value
    if (!limits) return null

    if (queueCount + files.length > limits.batch_max_files) {
      return `At most ${limits.batch_max_files} images per batch (queue ${queueCount}, selected ${files.length})`
    }

    const maxFileBytes = limits.max_file_mb * 1024 * 1024
    const maxTotalBytes = limits.max_total_mb * 1024 * 1024
    let newBytes = 0

    for (const file of files) {
      if (file.size > maxFileBytes) {
        return `"${file.name}" exceeds ${limits.max_file_mb} MB per-file limit`
      }
      newBytes += file.size
    }

    const projected = limits.total_bytes + newBytes
    if (projected > maxTotalBytes) {
      const needMb = ((projected - maxTotalBytes) / (1024 * 1024)).toFixed(1)
      return `Upload would exceed ${limits.max_total_mb} MB storage cap by ~${needMb} MB. Run cleanup first.`
    }

    return null
  }

  return { uploadLimits, batchInfoTooltip, loadUploadLimits, validateFiles }
})
