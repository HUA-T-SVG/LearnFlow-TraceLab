<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  value: number
  size?: number
  stroke?: number
  label?: string
  sub?: string
}>(), { size: 132, stroke: 9, label: '综合掌握度', sub: '' })

const gradId = `mr-${Math.random().toString(36).slice(2, 8)}`
const radius = computed(() => (props.size - props.stroke) / 2)
const circ = computed(() => 2 * Math.PI * radius.value)
const offset = computed(() => circ.value * (1 - Math.max(0, Math.min(1, props.value))))
const color = computed(() => {
  if (props.value >= 0.75) return '#2dd4bf'
  if (props.value >= 0.5) return '#22d3ee'
  if (props.value >= 0.3) return '#fbbf24'
  return '#fb7185'
})
</script>

<template>
  <div class="ring-wrap" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" class="ring-svg">
      <defs>
        <linearGradient :id="gradId" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#22d3ee" />
          <stop offset="55%" stop-color="#6366f1" />
          <stop offset="100%" stop-color="#a855f7" />
        </linearGradient>
      </defs>
      <circle
        :cx="size / 2" :cy="size / 2" :r="radius"
        fill="none" stroke="rgba(255,255,255,0.07)" :stroke-width="stroke"
      />
      <circle
        :cx="size / 2" :cy="size / 2" :r="radius"
        fill="none" :stroke="`url(#${gradId})`" :stroke-width="stroke"
        stroke-linecap="round"
        :stroke-dasharray="circ"
        :stroke-dashoffset="offset"
        :transform="`rotate(-90 ${size / 2} ${size / 2})`"
        class="ring-progress"
      />
    </svg>
    <div class="ring-center">
      <div class="ring-value mono">{{ (value * 100).toFixed(0) }}<span class="pct">%</span></div>
      <div class="ring-label">{{ label }}</div>
      <div v-if="sub" class="ring-sub" :style="{ color }">{{ sub }}</div>
    </div>
  </div>
</template>

<style scoped>
.ring-wrap { position: relative; display: grid; place-items: center; }
.ring-svg { position: absolute; inset: 0; filter: drop-shadow(0 0 10px rgba(34, 211, 238, 0.25)); }
.ring-progress { transition: stroke-dashoffset 1.1s cubic-bezier(0.2, 0.8, 0.2, 1); }
.ring-center { text-align: center; position: relative; z-index: 1; }
.ring-value { font-size: 30px; font-weight: 600; letter-spacing: -0.03em; line-height: 1; }
.ring-value .pct { font-size: 13px; color: var(--text-3); margin-left: 1px; }
.ring-label { font-size: 10.5px; color: var(--text-3); margin-top: 6px; letter-spacing: 0.04em; }
.ring-sub { font-size: 10px; margin-top: 3px; font-family: var(--font-mono); }
</style>
