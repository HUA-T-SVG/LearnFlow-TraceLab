<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { Activity, Zap, TimerReset } from 'lucide-vue-next'
import { useEChart, chartTooltip, axisLabel, axisLine, splitLine } from '@/utils/chart'
import { simulateTcp, type TcpLoss } from '@/engine/labTcp'

const ssthresh = ref(16)
const cwnd = ref(1)
const lossRound = ref(10)
const lossType = ref<TcpLoss>('timeout')
const rounds = ref(24)

const result = computed(() => simulateTcp({
  ssthresh: ssthresh.value,
  cwnd: cwnd.value,
  lossRound: lossRound.value,
  lossType: lossType.value,
  rounds: rounds.value
}))

const chartEl = ref<HTMLElement>()
useEChart(chartEl, () => ({
  grid: { left: 44, right: 18, top: 34, bottom: 30 },
  legend: {
    top: 2, right: 4, itemWidth: 12, itemHeight: 6, itemGap: 12,
    textStyle: { color: '#8ea4c8', fontSize: 9 }
  },
  tooltip: {
    ...chartTooltip,
    trigger: 'axis',
    formatter: (params: any) => {
      const p = Array.isArray(params) ? params[0] : params
      const idx = p?.dataIndex ?? 0
      const point = result.value.points[idx]
      if (!point) return ''
      return [
        `<b>第 ${point.round} 轮</b>`,
        `cwnd：${point.cwnd} 个报文段`,
        `ssthresh：${point.ssthresh}`,
        `阶段：${point.phase}`,
        point.event ? `<span style="color:#ffb8c4">${point.event}</span>` : ''
      ].filter(Boolean).join('<br/>')
    }
  },
  xAxis: {
    type: 'category',
    data: result.value.points.map(p => `${p.round}`),
    name: 'RTT 轮次',
    nameTextStyle: { color: '#607394', fontSize: 9 },
    axisLabel,
    axisLine,
    axisTick: { show: false }
  },
  yAxis: {
    type: 'value',
    name: 'cwnd（报文段）',
    nameTextStyle: { color: '#607394', fontSize: 9 },
    axisLabel,
    splitLine
  },
  series: [
    {
      name: 'cwnd',
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 4,
      data: result.value.points.map(p => p.cwnd),
      lineStyle: { width: 2.2, color: '#22d3ee' },
      itemStyle: { color: '#22d3ee' },
      areaStyle: { color: 'rgba(34, 211, 238, 0.1)' },
      markLine: {
        silent: true,
        symbol: 'none',
        lineStyle: { color: 'rgba(251, 113, 133, 0.5)', type: 'dashed' },
        label: { color: '#ffb8c4', fontSize: 9, formatter: '丢包事件' },
        data: [{ xAxis: `${lossRound.value}` }]
      }
    },
    {
      name: 'ssthresh',
      type: 'line',
      step: 'end',
      symbol: 'none',
      data: result.value.points.map(p => p.ssthresh),
      lineStyle: { width: 1.6, color: '#fbbf24', type: 'dashed' },
      itemStyle: { color: '#fbbf24' }
    }
  ]
}) as EChartsOption, () => [ssthresh.value, cwnd.value, lossRound.value, lossType.value, rounds.value])

const phaseColor = (phase: string) => phase.includes('慢启动')
  ? '#22d3ee'
  : phase.includes('拥塞避免')
    ? '#8b5cf6'
    : '#fb7185'

const insight = computed(() => {
  const r = result.value
  const lossPoint = r.points[lossRound.value]
  const before = r.points[lossRound.value - 1]?.cwnd ?? 0
  const parts = [
    `初始 ssthresh=${ssthresh.value}、cwnd=${cwnd.value}。`
  ]
  if (lossType.value === 'timeout') {
    parts.push(`第 ${lossRound.value} 轮发生超时：丢包前 cwnd=${before}，ssthresh 降到 ${r.ssthreshAfter}，cwnd 直接回到 1。`)
  } else {
    parts.push(`第 ${lossRound.value} 轮收到 3 个重复 ACK：丢包前 cwnd=${before}，ssthresh 降到 ${r.ssthreshAfter}，cwnd 进入快速恢复。`)
  }
  if (r.recoveryRounds >= 0) {
    parts.push(`之后用了 ${r.recoveryRounds} 轮才回到丢包前的窗口水平（${before}），期间共发送约 ${r.totalPackets} 个报文段。`)
  } else {
    parts.push(`观察窗口内尚未回到丢包前的窗口水平，可以增大轮次继续观察恢复过程。`)
  }
  parts.push(`峰值 cwnd=${r.peak}，平均 cwnd=${r.avg.toFixed(1)}，按 RTT=40ms、MSS=1500B 估算吞吐约 ${r.throughputMbps.toFixed(1)} Mbps。`)
  return parts.join('')
})

function reset() {
  ssthresh.value = 16
  cwnd.value = 1
  lossRound.value = 10
  lossType.value = 'timeout'
  rounds.value = 24
}

function buildReport() {
  const r = result.value
  return [
    '# 408 仿真实验报告 · TCP 拥塞控制',
    '',
    `- 参数：初始 ssthresh ${ssthresh.value} / 初始 cwnd ${cwnd.value} / 第 ${lossRound.value} 轮丢包 / 类型 ${lossType.value === 'timeout' ? '超时' : '三个重复 ACK'} / 观察 ${rounds.value} 轮`,
    `- 峰值 cwnd：${r.peak}`,
    `- 平均 cwnd：${r.avg.toFixed(2)}`,
    `- 丢包后恢复轮数：${r.recoveryRounds >= 0 ? r.recoveryRounds : '窗口内未恢复'}`,
    `- 估算吞吐：${r.throughputMbps.toFixed(2)} Mbps（RTT=40ms，MSS=1500B）`,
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
        <span class="chip cyan"><Activity :size="11" /> TCP RENO</span>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>初始慢启动阈值</span><b class="mono">{{ ssthresh }}</b></div>
        <input v-model.number="ssthresh" type="range" min="4" max="32" step="2" class="lab-range" />
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>初始拥塞窗口</span><b class="mono">{{ cwnd }}</b></div>
        <input v-model.number="cwnd" type="range" min="1" max="4" step="1" class="lab-range" />
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>丢包发生轮次</span><b class="mono">第 {{ lossRound }} 轮</b></div>
        <input v-model.number="lossRound" type="range" min="3" max="20" step="1" class="lab-range" />
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>丢包类型</span><b class="mono">{{ lossType === 'timeout' ? '超时' : '3 个重复 ACK' }}</b></div>
        <div class="lab-seg">
          <button class="lab-seg-btn" :class="{ on: lossType === 'timeout' }" @click="lossType = 'timeout'">超时</button>
          <button class="lab-seg-btn" :class="{ on: lossType === 'triple' }" @click="lossType = 'triple'">3 个 ACK</button>
        </div>
      </div>

      <div class="lab-hint">
        <TimerReset :size="12" />
        <span>按 Reno 规则逐轮演化，cwnd 与 ssthresh 同步更新。</span>
      </div>
    </div>

    <div class="glass card-pad lab-viz">
      <div class="section-head">
        <div class="sh-title">关键指标</div>
        <span class="chip violet"><Zap :size="11" /> RENO</span>
      </div>
      <div class="lab-metric-grid">
        <div class="lab-metric"><span>峰值 cwnd</span><b style="color: var(--cyan)">{{ result.peak }}</b></div>
        <div class="lab-metric"><span>平均 cwnd</span><b>{{ result.avg.toFixed(1) }}</b></div>
        <div class="lab-metric"><span>ssthresh 变化</span><b>{{ result.ssthreshBefore }} → {{ result.ssthreshAfter }}</b></div>
        <div class="lab-metric"><span>恢复轮数</span><b>{{ result.recoveryRounds >= 0 ? result.recoveryRounds : '未恢复' }}</b></div>
        <div class="lab-metric"><span>发送报文段</span><b>{{ result.totalPackets }}</b></div>
        <div class="lab-metric"><span>估算吞吐</span><b style="color: var(--mint)">{{ result.throughputMbps.toFixed(1) }} Mbps</b></div>
      </div>

      <div class="lab-strip-label">逐轮阶段轨迹</div>
      <div class="phase-strip">
        <i
          v-for="p in result.points.slice(1)" :key="p.round"
          :style="{ background: phaseColor(p.phase) }"
          :title="`第 ${p.round} 轮 · ${p.phase} · cwnd=${p.cwnd}`"
        />
      </div>
      <div class="lab-legend">
        <span class="dot" style="background: #22d3ee" /> 慢启动
        <span class="dot" style="background: #8b5cf6" /> 拥塞避免
        <span class="dot" style="background: #fb7185" /> 丢包恢复
      </div>

      <div class="tcp-formula">
        <div><b>慢启动</b><span>cwnd &lt; ssthresh：每 RTT 翻倍</span></div>
        <div><b>拥塞避免</b><span>cwnd ≥ ssthresh：每 RTT +1</span></div>
        <div><b>超时</b><span>ssthresh = cwnd/2，cwnd = 1</span></div>
        <div><b>3 个重复 ACK</b><span>ssthresh = cwnd/2，cwnd = ssthresh</span></div>
      </div>
    </div>

    <div class="glass card-pad lab-chart-card">
      <div class="section-head">
        <div class="sh-title">拥塞窗口随时间演化</div>
        <span class="chip mint">CWND / SSTHRESH</span>
      </div>
      <div ref="chartEl" class="lab-chart" />
    </div>

    <div class="glass card-pad lab-insight">
      <div class="section-head">
        <div class="sh-title">实时结论</div>
        <span class="chip amber">OBSERVE</span>
      </div>
      <p class="lab-insight-text">{{ insight }}</p>
      <div class="lab-tip">
        <b>观察要点</b>
        <span>把丢包类型从「超时」切到「3 个重复 ACK」，对比 cwnd 是回到 1 还是停在 ssthresh，就能直观看到快速恢复的价值。</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.phase-strip { display: flex; gap: 3px; flex-wrap: wrap; }
.phase-strip i { width: 14px; height: 14px; border-radius: 4px; opacity: 0.85; }
.lab-legend .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; margin-right: 4px; }
.tcp-formula { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 14px; }
.tcp-formula div { padding: 8px 10px; border-radius: 9px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.022); }
.tcp-formula b { display: block; font-size: 9.5px; color: var(--cyan); margin-bottom: 3px; }
.tcp-formula span { font-size: 9.5px; color: var(--text-3); line-height: 1.5; }
</style>
