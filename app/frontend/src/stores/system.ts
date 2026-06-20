import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getSystemInfo } from '../api/deepgaze'
import { useLogStore } from './log'

/**
 * System capabilities reported by the backend (currently CUDA availability,
 * used to enable the GPU device option).
 */
export const useSystemStore = defineStore('system', () => {
  const hasCuda = ref(false)

  async function loadSystemInfo() {
    const log = useLogStore()
    try {
      const info = await getSystemInfo()
      hasCuda.value = info.cuda_available
      if (info.cuda_available) log.addLog('[System] CUDA GPU detected; you can switch to GPU acceleration')
      else log.addLog('[System] No CUDA GPU detected; using CPU mode')
    } catch {
      log.addLog('[System] Connecting to backend...', 'warn')
    }
  }

  return { hasCuda, loadSystemInfo }
})
