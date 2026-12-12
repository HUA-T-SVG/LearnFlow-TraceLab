<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { Cpu, Sparkles, TriangleAlert, Layers3 } from 'lucide-vue-next'
import { useEChart, chartTooltip, axisLabel, axisLine, splitLine } from '@/utils/chart'
import { CACHE_SIZES, buildCacheTrace, cacheCurve, simulateCache, type CacheMapping } from '@/engine/labCache'

const MAPPING_LABEL: Record<CacheMapping, string> = {
  direct: '直接映射',
  '2way': '2 路组相联',
  '4way': '4 路组相联',
  '8way': '8 路组相联',
  full: '全相联'
}

const trace = buildCacheTrace()
const capIndex = ref(5)
const blockSize = ref(64)
const mapping = ref<CacheMapping>('4way')

const capacityKB = computed(() => CACHE_SIZES[capIndex.value])
const sim = computed(() => simulateCache({ capacityKB: capacityKB.value, blockSize: blockSize.value, mapping: mapping.value }, trace))
const layout = computed(() => sim.value.layout)
const curve = computed(() => cacheCurve(blockSize.value, mapping.value))

const curveEl = ref<HTMLElement>()
useEChart(curveEl, () => ({
  grid: { left: 46, right: 20, top: 28, bottom: 30 },
  tooltip: {
    ...chartTooltip,
    trigger: 'axis',
    valueFormatter: (v: unknown) => `${Number(v).toFixed(1)}%`
  },
  xAxis: {
    type: 'category',
    data: CACHE_SIZES.map(s => `${s}KB`),
    axisLabel,
    axisLine,
    axisTick: { show: false }
  },
  yAxis: {
    type: 'value',
    min: 0,
    max: 100,
    axisLabel: { ...axisLabel, formatter: '{value}%' },
    splitLine
  },
  series: [{
    type: 'line',
    smooth: true,
    symbol: 'circle',
    symbolSize: 6,
    data: curve.value.map(p => Number((p.hitRate * 100).toFixed(1))),
    lineStyle: { width: 2, color: '#22d3ee' },
    itemStyle: { color: '#22d3ee' },
    areaStyle: { color: 'rgba(34, 211, 238, 0.12)' },
    markPoint: {
      symbol: 'circle',
      symbolSize: 12,
      itemStyle: { color: '#fbbf24', borderColor: '#050912', borderWidth: 2 },
      label: { show: true, position: 'top', color: '#fbbf24', fontSize: 9, formatter: `${(sim.value.hitRate * 100).toFixed(1)}%` },
      data: [{ coord: [`${capacityKB.value}KB`, Number((sim.value.hitRate * 100).toFixed(1))] }]
    }
  }]
}) as EChartsOption, () => [capacityKB.value, blockSize.value, mapping.value])

const bitWidth = (bits: number) => `${Math.max(0, bits) / 32 * 100}%`

const insight = computed(() => {
  const l = layout.value
  if (!l.valid) return '当前参数组合无法形成合法的地址划分，请调整块大小或容量。'
  const rate = (sim.value.hitRate * 100).toFixed(1)
  const doubleCap = Math.min(64, capacityKB.value * 2)
  const doubleRate = doubleCap === capacityKB.value
    ? null
    : simulateCache({ capacityKB: doubleCap, blockSize: blockSize.value, mapping: mapping.value }, trace).hitRate * 100
  const directRate = simulateCache({ capacityKB: capacityKB.value, blockSize: blockSize.value, mapping: 'direct' }, trace).hitRate * 100
  const fourRate = simulateCache({ capacityKB: capacityKB.value, blockSize: blockSize.value, mapping: '4way' }, trace).hitRate * 100
  const parts = [
    `当前 ${capacityKB.value} KB、块大小 ${blockSize.value} B、${MAPPING_LABEL[mapping.value]}：共 ${l.lines} 行，划分为 ${l.sets} 组 × ${l.assoc} 路。`,
    `32 位地址切成 Tag ${l.tagBits} 位 + Index ${l.indexBits} 位 + Offset ${l.offsetBits} 位。`,
    `在固定访问序列上命中率为 ${rate}%。`
  ]
  if (mapping.value === 'direct') {
    parts.push(`直接映射只有 1 路，冲突缺失最明显；改到 4 路组相联可提升到 ${fourRate.toFixed(1)}%。`)
  } else {
    parts.push(`相比直接映射的 ${directRate.toFixed(1)}%，当前组相联结构提升了 ${(sim.value.hitRate * 100 - directRate).toFixed(1)} 个百分点。`)
  }
  if (doubleRate !== null) {
    const delta = doubleRate - sim.value.hitRate * 100
    parts.push(delta > 0.05
      ? `容量翻倍到 ${doubleCap} KB 还可再提升 ${delta.toFixed(1)} 个百分点。`
      : `容量翻倍已几乎没有收益，说明当前主要受强制缺失或块大小限制。`)
  } else {
    parts.push('已到本实验的最大容量，继续观察块大小与相联度的影响。')
  }
  return parts.join('')
})

function reset() {
  capIndex.value = 5
  blockSize.value = 64
  mapping.value = '4way'
}

function buildReport() {
  const l = layout.value
  return [
    '# 408 仿真实验报告 · Cache 命中率',
    '',
    `- 参数：容量 ${capacityKB.value} KB / 块大小 ${blockSize.value} B / ${MAPPING_LABEL[mapping.value]}`,
    `- 结构：${l.lines} 行 = ${l.sets} 组 × ${l.assoc} 路`,
    `- 地址划分：Tag ${l.tagBits} 位 | Index ${l.indexBits} 位 | Offset ${l.offsetBits} 位`,
    `- 访问序列：4000 次（固定种子，含顺序、循环与随机局部性）`,
    `- 命中：${sim.value.hits} 次；缺失：${sim.value.misses} 次；命中率：${(sim.value.hitRate * 100).toFixed(2)}%`,
    '',
    '## 实验结论',
    '',
    insight.value
  ].join('\n')
}

defineExpose({ reset, buildReport })
</script>

<template>
  <div class="lab-grid">
    <div class="glass card-pad lab-control">
      <div class="section-head">
        <div class="sh-title">实验参数</div>
        <span class="chip cyan"><Cpu :size="11" /> CACHE</span>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>Cache 容量</span><b class="mono">{{ capacityKB }} KB</b></div>
        <input v-model.number="capIndex" type="range" min="0" max="6" step="1" class="lab-range" />
        <div class="lab-scale">
          <span v-for="s in CACHE_SIZES" :key="s" :class="{ on: s === capacityKB }">{{ s }}</span>
        </div>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>块大小</span><b class="mono">{{ blockSize }} B</b></div>
        <div class="lab-seg">
          <button v-for="b in [16, 32, 64, 128]" :key="b" class="lab-seg-btn" :class="{ on: blockSize === b }" @click="blockSize = b">{{ b }}B</button>
        </div>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>映射方式</span><b class="mono">{{ layout.assoc }} 路</b></div>
        <div class="lab-seg wrap">
          <button
            v-for="m in (['direct', '2way', '4way', '8way', 'full'] as CacheMapping[])" :key="m"
            class="lab-seg-btn" :class="{ on: mapping === m }" @click="mapping = m"
          >{{ m === 'direct' ? '直接' : m === 'full' ? '全相联' : m.replace('way', ' 路') }}</button>
        </div>
      </div>

      <div class="lab-hint">
        <Sparkles :size="12" />
        <span>命中率由 4000 条固定访问序列实时仿真，改参数立刻重算。</span>
      </div>
    </div>

    <div class="glass card-pad lab-viz">
      <div class="section-head">
        <div class="sh-title">地址位划分</div>
        <span class="chip violet"><Layers3 :size="11" /> 32-BIT ADDRESS</span>
      </div>
      <div class="bit-bar">
        <div v-if="layout.tagBits > 0" class="bit-seg tag" :style="{ width: bitWidth(layout.tagBits) }">
          <b>Tag</b><span>{{ layout.tagBits }} 位</span>
        </div>
        <div v-if="layout.indexBits > 0" class="bit-seg index" :style="{ width: bitWidth(layout.indexBits) }">
          <b>Index</b><span>{{ layout.indexBits }} 位</span>
        </div>
        <div class="bit-seg offset" :style="{ width: bitWidth(layout.offsetBits) }">
          <b>Offset</b><span>{{ layout.offsetBits }} 位</span>
        </div>
      </div>
      <div v-if="!layout.valid" class="lab-warn"><TriangleAlert :size="12" /> 当前参数无法形成合法划分</div>

      <div class="lab-metric-grid">
        <div class="lab-metric"><span>命中率</span><b style="color: var(--mint)">{{ (sim.hitRate * 100).toFixed(1) }}%</b></div>
        <div class="lab-metric"><span>缺失率</span><b style="color: var(--rose)">{{ (100 - sim.hitRate * 100).toFixed(1) }}%</b></div>
        <div class="lab-metric"><span>总行数</span><b>{{ layout.lines }}</b></div>
        <div class="lab-metric"><span>组 × 路</span><b>{{ layout.sets }} × {{ layout.assoc }}</b></div>
        <div class="lab-metric"><span>命中次数</span><b>{{ sim.hits }}</b></div>
        <div class="lab-metric"><span>缺失次数</span><b>{{ sim.misses }}</b></div>
      </div>

      <div class="lab-strip-label">最近 48 次访问</div>
      <div class="lab-strip">
        <i v-for="(h, i) in sim.recent" :key="i" :class="h ? 'hit' : 'miss'" :title="h ? '命中' : '缺失'" />
      </div>
      <div class="lab-legend"><span class="hit" /> 命中 <span class="miss" /> 缺失</div>
    </div>

    <div class="glass card-pad lab-chart-card">
      <div class="section-head">
        <div class="sh-title">命中率随容量变化</div>
        <span class="chip mint">LIVE CURVE</span>
      </div>
      <div ref="curveEl" class="lab-chart" />
    </div>

    <div class="glass card-pad lab-insight">
      <div class="section-head">
        <div class="sh-title">实时结论</div>
        <span class="chip amber">OBSERVE</span>
      </div>
      <p class="lab-insight-text">{{ insight }}</p>
      <div class="lab-tip">
        <b>观察要点</b>
        <span>容量变大通常提升命中率；但块太大反而可能因装入无关数据而降低局部性。</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bit-bar {
  display: flex; height: 58px; border-radius: 10px; overflow: hidden; border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.02);
}
.bit-seg {
  display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 3px;
  min-width: 0; transition: width 0.35s ease; border-right: 1px solid rgba(5, 9, 18, 0.6);
}
.bit-seg:last-child { border-right: none; }
.bit-seg b { font-size: 9px; letter-spacing: 0.12em; text-transform: uppercase; }
.bit-seg span { font-size: 10px; font-family: var(--font-mono); white-space: nowrap; }
.bit-seg.tag { background: rgba(139, 92, 246, 0.18); color: #c4b5fd; }
.bit-seg.index { background: rgba(34, 211, 238, 0.16); color: #9beaf7; }
.bit-seg.offset { background: rgba(251, 191, 36, 0.14); color: #ffe1a0; }
.lab-warn {
  display: flex; align-items: center; gap: 6px; margin-top: 9px; padding: 7px 10px; border-radius: 8px;
  font-size: 10px; color: #ffb8c4; border: 1px solid rgba(251, 113, 133, 0.3); background: rgba(251, 113, 133, 0.07);
}
</style>
