import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getStats, recordVisit, type Stats } from '../api/deepgaze'

// A visit counts at most once per 4h per browser: returning to the same tab
// hours later (or after closing/reopening) re-counts, but reloads do not.
const VISIT_DEDUP_MS = 4 * 60 * 60 * 1000
const VISIT_KEY = 'dg-last-visit'

/**
 * Usage stats (online / cumulative visits / cumulative analyses). Initial values
 * come from the REST API; live updates arrive via the WebSocket `stats` event,
 * which the log store forwards through `setStats`.
 */
export const useStatsStore = defineStore('stats', () => {
  const stats = ref<Stats>({ online: 0, total_visits: 0, total_analyses: 0 })

  const statVisits = computed(() => stats.value.total_visits.toLocaleString())
  const statAnalyses = computed(() => stats.value.total_analyses.toLocaleString())

  function setStats(s: Stats) {
    stats.value = s
  }

  async function recordVisitIfNeeded() {
    let last = 0
    try { last = Number(localStorage.getItem(VISIT_KEY)) || 0 } catch { /* ignore */ }
    const now = Date.now()
    try {
      if (!last || now - last >= VISIT_DEDUP_MS) {
        stats.value = await recordVisit()
        try { localStorage.setItem(VISIT_KEY, String(now)) } catch { /* ignore */ }
      } else {
        stats.value = await getStats()
      }
    } catch { /* backend may be starting; WS stats will catch up */ }
  }

  return { stats, statVisits, statAnalyses, setStats, recordVisitIfNeeded }
})
