<script setup lang="ts">
import { storeToRefs } from 'pinia'
import { useThemeStore } from '../stores/theme'
import { useStatsStore } from '../stores/stats'
import { useLogStore } from '../stores/log'

const themeStore = useThemeStore()
const statsStore = useStatsStore()
const logStore = useLogStore()

const { isDark } = storeToRefs(themeStore)
const { stats, statVisits, statAnalyses } = storeToRefs(statsStore)
const { connected } = storeToRefs(logStore)
</script>

<template>
  <header class="topbar">
    <div class="topbar-brand">
      <div class="brand-mark">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
          <circle cx="10" cy="10" r="8" stroke="currentColor" stroke-width="1" opacity="0.4"/>
          <circle cx="10" cy="10" r="4" fill="currentColor" opacity="0.85"/>
          <circle cx="10" cy="10" r="1.2" fill="var(--bg-base)"/>
        </svg>
      </div>
      <span class="brand-name">DeepGaze</span>
      <span class="brand-sep"></span>
      <span class="brand-sub">Visual Saliency Analysis</span>
    </div>
    <div class="topbar-right">
      <!-- Theme toggle -->
      <button class="theme-toggle" @click="themeStore.toggleTheme($event)" :title="isDark ? 'Switch to light mode' : 'Switch to dark mode'">
        <transition name="icon-swap" mode="out-in">
          <svg v-if="isDark" key="sun" width="16" height="16" viewBox="0 0 16 16" fill="none">
            <circle cx="8" cy="8" r="3" stroke="currentColor" stroke-width="1.3"/>
            <path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3.05 3.05l1.06 1.06M11.89 11.89l1.06 1.06M3.05 12.95l1.06-1.06M11.89 4.11l1.06-1.06" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
          <svg v-else key="moon" width="16" height="16" viewBox="0 0 16 16" fill="none">
            <path d="M13.5 9.5A6 6 0 016.5 2.5a6 6 0 100 11 6 6 0 007-4z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>
          </svg>
        </transition>
      </button>
      <div class="stat-pills">
        <span class="stat-pill online" title="People online now">
          <span class="stat-live-dot"></span>
          <span class="stat-num">{{ stats.online }}</span>
          <span class="stat-cap">online</span>
        </span>
        <span class="stat-pill" :title="`${statVisits} total visits`">
          <svg width="12" height="12" viewBox="0 0 14 14" fill="none" aria-hidden="true">
            <path d="M1 7s2.2-4 6-4 6 4 6 4-2.2 4-6 4-6-4-6-4z" stroke="currentColor" stroke-width="1.1"/>
            <circle cx="7" cy="7" r="1.7" stroke="currentColor" stroke-width="1.1"/>
          </svg>
          <span class="stat-num">{{ statVisits }}</span>
        </span>
        <span class="stat-pill" :title="`${statAnalyses} images analyzed`">
          <svg width="12" height="12" viewBox="0 0 14 14" fill="none" aria-hidden="true">
            <rect x="1.5" y="2.5" width="11" height="9" rx="1.3" stroke="currentColor" stroke-width="1.1"/>
            <path d="M2 9.5l3-2.6 2.3 2 2.2-1.6 2.3 2" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/>
            <circle cx="5" cy="5.2" r="0.9" fill="currentColor"/>
          </svg>
          <span class="stat-num">{{ statAnalyses }}</span>
        </span>
      </div>
      <div class="ws-badge" :class="connected ? 'on' : 'off'">
        <span class="ws-dot"></span>
        <span>{{ connected ? 'Connected' : 'Offline' }}</span>
      </div>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  flex-shrink: 0; height: 52px;
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 22px;
  background: var(--topbar-bg);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-bottom: 1px solid var(--border-faint);
  z-index: 20;
}
.topbar-brand { display: flex; align-items: center; gap: 9px; }
.brand-mark { color: var(--accent-violet); display: flex; align-items: center; }
.brand-name {
  font-family: var(--font-display);
  font-size: 17px; font-weight: 600; letter-spacing: 0.04em;
  color: var(--text-primary);
}
.brand-sep {
  width: 1px; height: 14px;
  background: var(--border-soft); margin: 0 4px;
}
.brand-sub {
  font-size: 10px; color: var(--text-muted);
  letter-spacing: 0.1em; text-transform: uppercase;
}
.topbar-right { display: flex; align-items: center; gap: 10px; }

/* Theme toggle button */
.theme-toggle {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-faint);
  color: var(--text-secondary);
  transition: all 0.2s ease;
}
.theme-toggle:hover { background: var(--bg-elevated); color: var(--text-primary); border-color: var(--border-soft); }
.theme-toggle svg { overflow: visible; }

.stat-pills { display: flex; align-items: center; gap: 6px; }
.stat-pill {
  display: inline-flex; align-items: center; gap: 5px;
  font-family: var(--font-mono); font-size: 10.5px;
  padding: 3px 9px; border-radius: 20px;
  border: 1px solid var(--border-faint);
  background: var(--bg-surface);
  color: var(--text-secondary);
}
.stat-pill svg { color: var(--text-muted); flex-shrink: 0; }
.stat-num { font-variant-numeric: tabular-nums; letter-spacing: 0.02em; }
.stat-cap {
  font-size: 9px; color: var(--text-muted);
  letter-spacing: 0.06em; text-transform: uppercase;
}
.stat-pill.online { color: var(--accent-teal); border-color: rgba(94,234,212,0.2); }
.stat-live-dot {
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--accent-teal);
  box-shadow: 0 0 4px rgba(94,234,212,0.6);
  animation: pulse-dot 2.5s ease-in-out infinite;
}

.ws-badge {
  display: flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 10.5px;
  padding: 3px 10px; border-radius: 20px;
  border: 1px solid var(--border-faint);
  background: var(--bg-surface);
}
.ws-badge.on { color: var(--accent-teal); border-color: rgba(94,234,212,0.2); }
.ws-badge.off { color: var(--text-muted); }
.ws-dot {
  width: 5px; height: 5px; border-radius: 50%;
  background: currentColor;
}
.ws-badge.on .ws-dot { animation: pulse-dot 2.5s ease-in-out infinite; }
@keyframes pulse-dot {
  0%,100% { box-shadow: 0 0 4px rgba(94,234,212,0.5); }
  50%      { box-shadow: 0 0 10px rgba(94,234,212,1); }
}

/* icon-swap transition */
.icon-swap-enter-active, .icon-swap-leave-active { transition: all 0.2s ease; }
.icon-swap-enter-from { opacity: 0; transform: rotate(-30deg) scale(0.8); }
.icon-swap-leave-to   { opacity: 0; transform: rotate(30deg) scale(0.8); }
</style>
