<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { Layers3, Database, TriangleAlert } from 'lucide-vue-next'
import { useEChart, chartTooltip, axisLabel, axisLine, splitLine } from '@/utils/chart'
import { VM_ALGOS, buildVmTrace, maxFramesFor, simulateVm, vmCurve, type VmAlgo } from '@/engine/labVm'

const ALGO_COLOR: Record<VmAlgo, string> = {
  FIFO: '#fbbf24',
  LRU: '#22d3ee',
  OPT: '#2dd4bf',
  CLOCK: '#8b5cf6'
}

const trace = buildVmTrace()
const pageSizeKB = ref(4)
const frames = ref(8)
const algo = ref<VmAlgo>('LRU')

const maxFrames = computed(() => maxFramesFor(pageSizeKB.value))
watch(pageSizeKB, () => {
  if (frames.value > maxFrames.value) frames.value = maxFrames.value
})

const sim = computed(() => simulateVm(trace, pageSizeKB.value, frames.value, algo.value))
const curves = computed(() => VM_ALGOS.map(a => ({
  algo: a,
  data: vmCurve(trace, pageSizeKB.value, a)
})))
const frameRange = computed(() => Array.from({ length: maxFrames.value - 1 }, (_, i) => i + 2))

const frameEl = ref<HTMLElement>()
useEChart(frameEl, () => ({
  grid: { left: 42, right: 16, top: 36, bottom: 30 },
  legend: {
    top: 2, right: 4, itemWidth: 10, itemHeight: 6, itemGap: 10,
    textStyle: { color: '#8ea4c8', fontSize: 9 }
  },
  tooltip: { ...chartTooltip, trigger: 'axis' },
  xAxis: {
    type: 'category',
    data: frameRange.value.map(f => `${f}`),
    name: '物理帧数',
    nameTextStyle: { color: '#607394', fontSize: 9 },
    axisLabel,
    axisLine,
    axisTick: { show: false }
  },
  yAxis: {
    type: 'value',
    name: '缺页次数',
    nameTextStyle: { color: '#607394', fontSize: 9 },
    axisLabel,
    splitLine
  },
  series: curves.value.map(c => ({
    name: c.algo,
    type: 'line',
    smooth: true,
    symbol: 'circle',
    symbolSize: c.algo === algo.value ? 7 : 4,
    data: c.data.map(p => p.faults),
    lineStyle: { width: c.algo === algo.value ? 2.6 : 1.4, color: ALGO_COLOR[c.algo] },
    itemStyle: { color: ALGO_COLOR[c.algo] },
    emphasis: { focus: 'series' },
    markLine: c.algo === 'FIFO' ? {
      silent: true,
      symbol: 'none',
      lineStyle: { color: 'rgba(251, 191, 36, 0.35)', type: 'dashed' },
      label: { color: '#fbbf24', fontSize: 9, formatter: `当前 ${frames.value} 帧` },
      data: [{ xAxis: `${frames.value}` }]
    } : undefined
  }))
}) as EChartsOption, () => [pageSizeKB.value, frames.value, algo.value])

const compare = computed(() => VM_ALGOS.map(a => ({
  algo: a,
  faults: simulateVm(trace, pageSizeKB.value, frames.value, a).faults
})))
const optFaults = computed(() => compare.value.find(c => c.algo === 'OPT')?.faults ?? 0)
const lruFaults = computed(() => compare.value.find(c => c.algo === 'LRU')?.faults ?? 0)

const belady = computed(() => {
  const curve = vmCurve(trace, pageSizeKB.value, 'FIFO')
  for (let i = 1; i < curve.length; i++) {
    if (curve[i].faults > curve[i - 1].faults) {
      return { from: curve[i - 1].frames, to: curve[i].frames, before: curve[i - 1].faults, after: curve[i].faults }
    }
  }
  return null
})

const insight = computed(() => {
  const s = sim.value
  const faultPct = (s.faultRate * 100).toFixed(1)
  const parts = [
    `页大小 ${pageSizeKB.value} KB、${s.frameCount} 个物理帧、${algo.value}：240 次访问中缺页 ${s.faults} 次（${faultPct}%），访问了 ${s.distinctPages} 个不同页面。`,
    `64 KB 地址空间被切成页号 ${s.pageBits} 位 + 页内偏移 ${s.offsetBits} 位。`
  ]
  if (algo.value === 'OPT') {
    parts.push('OPT 是理论下界，实际系统无法预知未来访问，只用来衡量其他算法的优化空间。')
  } else {
    parts.push(`同样 ${s.frameCount} 帧下 OPT 只缺页 ${optFaults.value} 次，比 ${algo.value} 少 ${s.faults - optFaults.value} 次，这就是可优化的空间。`)
  }
  if (belady.value) {
    parts.push(`注意：FIFO 在 ${belady.value.from} 帧时缺页 ${belady.value.before} 次，增加到 ${belady.value.to} 帧反而变成 ${belady.value.after} 次，出现 Belady 异常。`)
  }
  parts.push('增大页大小会减少页数与页表项，但页内碎片随之增加，需要权衡。')
  return parts.join('')
})

const marks = computed(() => {
  const t = sim.value.timeline
  return t.map((v, i) => (i === 0 ? v > 0 : v > t[i - 1])).slice(-60)
})

function reset() {
  pageSizeKB.value = 4
  frames.value = 8
  algo.value = 'LRU'
}

function buildReport() {
  const s = sim.value
  return [
    '# 408 仿真实验报告 · 虚拟内存缺页',
    '',
    `- 参数：页大小 ${pageSizeKB.value} KB / 物理帧 ${s.frameCount} / 算法 ${algo.value}`,
    `- 地址划分：页号 ${s.pageBits} 位 | 页内偏移 ${s.offsetBits} 位（64 KB 地址空间）`,
    `- 访问序列：240 次（固定种子，含顺序、循环与随机局部性）`,
    `- 缺页：${s.faults} 次；命中：${s.hits} 次；缺页率：${(s.faultRate * 100).toFixed(2)}%`,
    `- 不同页面数：${s.distinctPages}`,
    `- 同配置对比：${compare.value.map(c => `${c.algo}=${c.faults}`).join('，')}`,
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
        <span class="chip cyan"><Database :size="11" /> VIRTUAL MEMORY</span>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>页大小</span><b class="mono">{{ pageSizeKB }} KB</b></div>
        <div class="lab-seg">
          <button v-for="p in [1, 2, 4, 8]" :key="p" class="lab-seg-btn" :class="{ on: pageSizeKB === p }" @click="pageSizeKB = p">{{ p }}K</button>
        </div>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>物理帧数</span><b class="mono">{{ frames }} 帧</b></div>
        <input v-model.number="frames" type="range" min="2" :max="maxFrames" step="1" class="lab-range" />
        <div class="lab-scale">
          <span v-for="f in frameRange" :key="f" :class="{ on: f === frames }">{{ f }}</span>
        </div>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>置换算法</span><b class="mono">{{ algo }}</b></div>
        <div class="lab-seg wrap">
          <button v-for="a in VM_ALGOS" :key="a" class="lab-seg-btn" :class="{ on: algo === a }" @click="algo = a">{{ a }}</button>
        </div>
      </div>

      <div class="lab-hint">
        <Layers3 :size="12" />
        <span>访问序列固定，切换算法即可公平对比缺页次数。</span>
      </div>
    </div>

    <div class="glass card-pad lab-viz">
      <div class="section-head">
        <div class="sh-title">页内划分与物理帧</div>
        <span class="chip violet"><Layers3 :size="11" /> PAGE / FRAME</span>
      </div>
      <div class="vm-bits">
        <div class="vm-bit page" :style="{ width: `${sim.pageBits / 16 * 100}%` }"><b>页号</b><span>{{ sim.pageBits }} 位</span></div>
        <div class="vm-bit offset" :style="{ width: `${sim.offsetBits / 16 * 100}%` }"><b>页内偏移</b><span>{{ sim.offsetBits }} 位</span></div>
      </div>

      <div class="lab-metric-grid">
        <div class="lab-metric"><span>缺页次数</span><b style="color: var(--rose)">{{ sim.faults }}</b></div>
        <div class="lab-metric"><span>缺页率</span><b style="color: var(--rose)">{{ (sim.faultRate * 100).toFixed(1) }}%</b></div>
        <div class="lab-metric"><span>不同页面</span><b>{{ sim.distinctPages }}</b></div>
        <div class="lab-metric"><span>物理内存</span><b>{{ sim.frameCount * pageSizeKB }} KB</b></div>
        <div class="lab-metric"><span>命中次数</span><b>{{ sim.hits }}</b></div>
        <div class="lab-metric"><span>访问总数</span><b>240</b></div>
      </div>

      <div class="lab-strip-label">最终驻留页框</div>
      <div class="frame-row">
        <div v-for="(p, i) in sim.frames" :key="i" class="frame-box" :class="{ empty: p === null }">
          <span class="fb-idx mono">{{ i }}</span>
          <b>{{ p === null ? '—' : `P${p}` }}</b>
        </div>
      </div>

      <div class="lab-strip-label">最近 60 次访问</div>
      <div class="lab-strip">
        <i v-for="(m, i) in marks" :key="i" :class="m ? 'miss' : 'hit'" :title="m ? '缺页' : '命中'" />
      </div>
      <div class="lab-legend"><span class="hit" /> 命中 <span class="miss" /> 缺页</div>
    </div>

    <div class="glass card-pad lab-chart-card">
      <div class="section-head">
        <div class="sh-title">缺页次数 · 算法对比</div>
        <span class="chip mint">4 ALGORITHMS</span>
      </div>
      <div ref="frameEl" class="lab-chart" />
    </div>

    <div class="glass card-pad lab-insight">
      <div class="section-head">
        <div class="sh-title">实时结论</div>
        <span class="chip amber">OBSERVE</span>
      </div>
      <p class="lab-insight-text">{{ insight }}</p>
      <div v-if="belady" class="lab-warn">
        <TriangleAlert :size="12" />
        检测到 Belady 异常：帧数增加，缺页反而上升。
      </div>
      <div class="lab-tip">
        <b>对比记忆</b>
        <span>LRU 近似“最近用过的还会用”；OPT 看未来；FIFO 只看进入顺序，可能出现 Belady 异常；CLOCK 是 LRU 的低开销近似。</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.vm-bits { display: flex; height: 52px; border-radius: 10px; overflow: hidden; border: 1px solid var(--line); }
.vm-bit {
  display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 3px;
  transition: width 0.35s ease;
}
.vm-bit b { font-size: 9px; letter-spacing: 0.1em; }
.vm-bit span { font-size: 10px; font-family: var(--font-mono); }
.vm-bit.page { background: rgba(139, 92, 246, 0.18); color: #c4b5fd; }
.vm-bit.offset { background: rgba(251, 191, 36, 0.14); color: #ffe1a0; }
.frame-row { display: flex; flex-wrap: wrap; gap: 6px; }
.frame-box {
  width: 52px; padding: 7px 4px; border-radius: 9px; text-align: center;
  border: 1px solid rgba(34, 211, 238, 0.24); background: rgba(34, 211, 238, 0.07);
}
.frame-box.empty { border-color: var(--line); background: rgba(255, 255, 255, 0.02); opacity: 0.5; }
.fb-idx { display: block; font-size: 7.5px; color: var(--text-3); }
.frame-box b { font-size: 11px; color: #9beaf7; font-family: var(--font-mono); }
.lab-warn {
  display: flex; align-items: center; gap: 6px; margin-top: 10px; padding: 7px 10px; border-radius: 8px;
  font-size: 10px; color: #ffe1a0; border: 1px solid rgba(251, 191, 36, 0.3); background: rgba(251, 191, 36, 0.07);
}
</style>
