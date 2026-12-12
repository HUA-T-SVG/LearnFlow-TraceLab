<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import {
  Route, Cpu, Search, ListTree, ShieldAlert, Zap, MemoryStick, TriangleAlert,
  HardDrive, RotateCcw, Globe2, Play, Pause, ChevronDown, Check, ArrowRight,
  GraduationCap, Sigma, Sparkles, CircleCheck
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import { useEChart, chartTooltip, axisLabel, splitLine } from '@/utils/chart'
import {
  courseMatrix, journeyStages, latencyLadder, networkBranch
} from '@/data/journey'

const ICONS: Record<string, any> = {
  cpu: Cpu,
  search: Search,
  table: ListTree,
  shield: ShieldAlert,
  zap: Zap,
  memory: MemoryStick,
  alert: TriangleAlert,
  drive: HardDrive,
  rotate: RotateCcw,
  globe: Globe2
}

const allStages = computed(() => [...journeyStages, networkBranch])
const expanded = ref<string[]>([journeyStages[0].id])
const visited = ref<string[]>([journeyStages[0].id])
const activeId = ref<string>(journeyStages[0].id)
const auto = ref(false)
let timer: number | undefined

const allExpanded = computed(() => allStages.value.every(s => expanded.value.includes(s.id)))
const progress = computed(() => visited.value.length / allStages.value.length)
const pad = (n: number) => String(n).padStart(2, '0')

function isOpen(id: string) {
  return expanded.value.includes(id)
}

function visit(id: string) {
  if (!visited.value.includes(id)) visited.value.push(id)
}

function openStage(id: string) {
  if (!expanded.value.includes(id)) expanded.value.push(id)
  visit(id)
  activeId.value = id
}

function toggle(id: string) {
  const idx = expanded.value.indexOf(id)
  if (idx >= 0) expanded.value.splice(idx, 1)
  else openStage(id)
  activeId.value = id
}

function toggleAll() {
  if (allExpanded.value) {
    expanded.value = []
    return
  }
  expanded.value = allStages.value.map(s => s.id)
  visited.value = allStages.value.map(s => s.id)
}

function jump(id: string) {
  stopTour()
  openStage(id)
  nextTick(() => {
    document.getElementById(`stage-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

function stopTour() {
  auto.value = false
  if (timer) {
    clearInterval(timer)
    timer = undefined
  }
}

function toggleTour() {
  if (auto.value) {
    stopTour()
    return
  }
  auto.value = true
  let i = allStages.value.findIndex(s => s.id === activeId.value)
  if (i < 0 || i >= allStages.value.length - 1) i = 0
  const step = () => {
    if (i >= allStages.value.length) {
      stopTour()
      return
    }
    const stage = allStages.value[i]
    openStage(stage.id)
    nextTick(() => {
      document.getElementById(`stage-${stage.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    })
    i += 1
  }
  step()
  if (auto.value) timer = window.setInterval(step, 3400)
}

onUnmounted(stopTour)

function fmtNs(ns: number) {
  if (ns >= 1e6) return `${(ns / 1e6).toFixed(0)} ms`
  if (ns >= 1e3) return `${(ns / 1e3).toFixed(0)} μs`
  return `${ns} ns`
}

const ladderEl = ref<HTMLElement>()
useEChart(ladderEl, () => ({
  grid: { left: 80, right: 58, top: 12, bottom: 26 },
  tooltip: {
    ...chartTooltip,
    trigger: 'item',
    valueFormatter: (v: unknown) => fmtNs(Number(v))
  },
  xAxis: {
    type: 'log',
    min: 0.5,
    max: 20000000,
    axisLabel: { ...axisLabel, formatter: (v: number) => fmtNs(v) },
    splitLine
  },
  yAxis: {
    type: 'category',
    data: latencyLadder.map(l => l.name),
    axisLabel,
    axisLine: { show: false },
    axisTick: { show: false }
  },
  series: [{
    type: 'bar',
    barWidth: 9,
    showBackground: true,
    backgroundStyle: { color: 'rgba(122, 170, 255, 0.05)', borderRadius: 4 },
    data: latencyLadder.map(l => ({
      value: l.ns,
      itemStyle: { color: l.color, borderRadius: [0, 4, 4, 0] }
    })),
    label: {
      show: true,
      position: 'right',
      color: '#8ea4c8',
      fontSize: 9,
      formatter: (p: any) => fmtNs(Number(p.value))
    }
  }]
}) as EChartsOption)
</script>

<template>
  <div class="journey-page">
    <PageHeader
      eyebrow="CROSS-COURSE JOURNEY"
      title="一条地址的旅程"
      desc="从 CPU 发出虚拟地址，到 TLB、页表、Cache、主存、缺页中断与 DMA 回写——点击任意一站，展开公式、真题映射与易错点。"
    >
      <template #actions>
        <button class="btn-ghost" @click="toggleAll">
          <ChevronDown :size="14" /> {{ allExpanded ? '收起全部' : '展开全部' }}
        </button>
        <button class="btn-primary" @click="toggleTour">
          <Pause v-if="auto" :size="14" />
          <Play v-else :size="14" />
          {{ auto ? '暂停漫游' : '自动漫游' }}
        </button>
      </template>
    </PageHeader>

    <div class="glass journey-hook">
      <div class="jh-left">
        <span class="chip cyan"><Route :size="11" /> ADDRESS JOURNEY</span>
        <h2>一条地址，串起 <span class="grad-text">四门 408</span></h2>
        <p>同一条存储访问路径，在计组里是地址转换与 Cache，在 OS 里是页表与缺页异常，在数据结构里是多级树与 LRU，在网络里是 DMA 与协议栈分层。</p>
        <div class="jh-stats">
          <div><b>1</b><span>条地址</span></div>
          <div><b>4</b><span>门课程</span></div>
          <div><b>9</b><span>站主线</span></div>
          <div><b>10⁷</b><span>倍延迟差</span></div>
        </div>
      </div>
      <div class="jh-chart">
        <div class="jh-chart-head">一次访问的延迟量级 <span>对数轴 · ns / µs / ms</span></div>
        <div ref="ladderEl" class="ladder-chart" />
        <div class="jh-chart-note">TLB / Cache 命中在纳秒级，缺页在毫秒级——这就是存储层次存在的理由。</div>
      </div>
    </div>

    <div class="journey-grid">
      <aside class="glass journey-map">
        <div class="jm-head">
          <span>行程地图</span>
          <span class="mono">{{ visited.length }}/{{ allStages.length }}</span>
        </div>
        <div class="bar jm-bar"><i :style="{ width: `${progress * 100}%` }" /></div>
        <button
          v-for="s in allStages" :key="s.id" class="jm-item"
          :class="{ on: activeId === s.id, visited: visited.includes(s.id), branch: s.id === 'network' }"
          @click="jump(s.id)"
        >
          <span class="jm-index mono">{{ s.id === 'network' ? '支' : pad(s.index) }}</span>
          <span class="jm-title">{{ s.title }}</span>
          <Check v-if="visited.includes(s.id)" :size="10" class="jm-check" />
        </button>
        <div class="jm-note">点击任意站点展开；「自动漫游」会依次打开并滚动定位。</div>
      </aside>

      <div class="journey-track">
        <div class="track-line" />

        <section
          v-for="s in allStages" :id="`stage-${s.id}`" :key="s.id"
          class="stage" :class="{ open: isOpen(s.id), active: activeId === s.id, branch: s.id === 'network' }"
        >
          <div
            class="stage-node mono" :style="{ borderColor: s.accent, color: s.accent }"
            :class="{ filled: isOpen(s.id) }"
          >{{ s.id === 'network' ? '支' : pad(s.index) }}</div>

          <div
            class="stage-card glass"
            :style="activeId === s.id ? { borderColor: `${s.accent}66`, boxShadow: `0 0 30px ${s.accent}14` } : {}"
          >
            <button class="sc-head" @click="toggle(s.id)">
              <span
                class="sc-icon"
                :style="{ color: s.accent, background: `${s.accent}12`, borderColor: `${s.accent}33` }"
              >
                <component :is="ICONS[s.icon]" :size="17" />
              </span>
              <span class="sc-title">
                <span class="sc-kicker">
                  {{ s.courses.join(' · ') }} <span class="dot">·</span> {{ s.latency }}
                  <span v-if="s.id === 'network'" class="branch-badge">并行支线</span>
                </span>
                <h3>{{ s.title }}</h3>
                <p>{{ s.summary }}</p>
              </span>
              <ChevronDown :size="16" class="sc-chev" :class="{ rot: isOpen(s.id) }" />
            </button>

            <div v-if="isOpen(s.id)" class="sc-body">
              <p class="sc-detail">{{ s.detail }}</p>

              <div class="sc-block">
                <div class="sc-label"><Sigma :size="12" /> 关键公式</div>
                <div class="formula-grid">
                  <div v-for="f in s.formulas" :key="f.name" class="formula-card">
                    <div class="fc-name">{{ f.name }}</div>
                    <div class="fc-expr mono">{{ f.expr }}</div>
                    <div class="fc-note">{{ f.note }}</div>
                  </div>
                </div>
              </div>

              <div class="sc-block exam">
                <div class="sc-label">
                  <GraduationCap :size="12" /> 真题映射
                  <span class="exam-tag">考点改写</span>
                </div>
                <div class="exam-source">{{ s.exam.source }}</div>
                <p class="exam-q">{{ s.exam.question }}</p>
                <p class="exam-a"><b>采分点</b>{{ s.exam.answer }}</p>
              </div>

              <div class="sc-block">
                <div class="sc-label"><TriangleAlert :size="12" /> 易错点</div>
                <ul class="pitfalls">
                  <li v-for="p in s.pitfalls" :key="p">{{ p }}</li>
                </ul>
              </div>

              <div class="sc-links">
                <span v-for="l in s.links" :key="l" class="chip">{{ l }}</span>
              </div>
            </div>
          </div>
        </section>

        <div class="journey-end glass">
          <div class="je-head"><Sparkles :size="14" /> 全程回顾</div>
          <div class="je-flow">
            <template v-for="(s, i) in journeyStages" :key="s.id">
              <span class="je-stop">{{ s.title }}</span>
              <ArrowRight v-if="i < journeyStages.length - 1" :size="11" class="je-arrow" />
            </template>
          </div>
          <div class="je-quote">
            “一个虚拟地址，穿过 CPU、TLB、页表、Cache、主存、缺页异常和 DMA。四门课不是四本书，而是同一条路径上的不同视角。”
          </div>
          <div class="course-matrix">
            <div v-for="c in courseMatrix" :key="c.course" class="cm-card" :style="{ borderColor: `${c.color}2e` }">
              <div class="cm-course" :style="{ color: c.color }">{{ c.course }}</div>
              <p>{{ c.role }}</p>
              <div class="cm-points">{{ c.points }}</div>
            </div>
          </div>
          <div class="je-done">
            <CircleCheck :size="13" />
            <span v-if="visited.length === allStages.length">已探索全部 {{ allStages.length }} 站，这条地址旅程已经贯通。</span>
            <span v-else>已探索 {{ visited.length }} / {{ allStages.length }} 站，继续点击或开启自动漫游。</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.journey-hook {
  display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 20px;
  padding: 18px 20px; margin-bottom: 16px; border-radius: 16px;
}
.jh-left h2 { margin: 10px 0 0; font-size: 24px; letter-spacing: -0.01em; color: var(--text); }
.jh-left p { margin: 8px 0 0; font-size: 11px; color: var(--text-3); line-height: 1.85; max-width: 600px; }
.jh-stats { display: flex; gap: 26px; margin-top: 16px; flex-wrap: wrap; }
.jh-stats b { display: block; font-size: 22px; font-family: var(--font-mono); color: var(--cyan); line-height: 1; }
.jh-stats span { display: block; font-size: 8.5px; color: var(--text-3); margin-top: 5px; }
.jh-chart { border-radius: 12px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.018); padding: 10px 8px 6px; }
.jh-chart-head { display: flex; justify-content: space-between; gap: 8px; font-size: 9.5px; color: var(--text-2); padding: 0 6px; }
.jh-chart-head span { font-size: 8px; color: var(--text-3); }
.ladder-chart { height: 190px; width: 100%; }
.jh-chart-note { font-size: 8.5px; color: var(--text-3); line-height: 1.6; padding: 4px 6px 2px; }

.journey-grid { display: grid; grid-template-columns: 232px minmax(0, 1fr); gap: 18px; align-items: start; }

.journey-map { position: sticky; top: 84px; padding: 14px; border-radius: 16px; }
.jm-head { display: flex; justify-content: space-between; align-items: baseline; font-size: 11px; color: var(--text-2); }
.jm-head .mono { font-size: 9px; color: var(--text-3); }
.jm-bar { margin: 9px 0 10px; }
.jm-item {
  width: 100%; display: flex; align-items: center; gap: 7px; padding: 7px 8px; margin-bottom: 2px;
  border: none; border-radius: 8px; background: transparent; color: var(--text-3);
  text-align: left; cursor: pointer; transition: 0.16s;
}
.jm-item:hover { background: rgba(255, 255, 255, 0.04); color: var(--text-2); }
.jm-item.on { background: rgba(34, 211, 238, 0.1); color: #9beaf7; }
.jm-item.visited { color: var(--text-2); }
.jm-item.branch { border: 1px dashed rgba(251, 191, 36, 0.24); margin-top: 6px; }
.jm-index { width: 18px; flex: 0 0 auto; font-size: 8px; color: var(--text-3); }
.jm-item.on .jm-index { color: var(--cyan); }
.jm-title { flex: 1; min-width: 0; font-size: 9.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.jm-check { color: var(--mint); flex: 0 0 auto; }
.jm-note { margin-top: 10px; padding-top: 9px; border-top: 1px dashed var(--line); font-size: 8.5px; color: var(--text-3); line-height: 1.65; }

.journey-track { position: relative; padding-left: 44px; }
.track-line {
  position: absolute; left: 16px; top: 6px; bottom: 6px; width: 2px; border-radius: 2px;
  background: linear-gradient(180deg, #22d3ee, #8b5cf6 40%, #fb7185 70%, #fbbf24);
  opacity: 0.55;
}
.stage { position: relative; margin-bottom: 14px; }
.stage-node {
  position: absolute; left: -44px; top: 18px; width: 30px; height: 30px; border-radius: 50%;
  display: grid; place-items: center; z-index: 2; font-size: 8.5px;
  border: 1px solid; background: #07101e; transition: 0.2s;
}
.stage-node.filled { background: rgba(7, 16, 30, 0.9); box-shadow: 0 0 16px rgba(34, 211, 238, 0.18); }
.stage.branch .stage-node { border-radius: 9px; }
.stage-card { border-radius: 16px; border: 1px solid var(--line); overflow: hidden; transition: 0.2s; }
.stage-card:hover { border-color: var(--line-strong); }
.stage.branch .stage-card { border-style: dashed; border-color: rgba(251, 191, 36, 0.3); background: rgba(251, 191, 36, 0.025); }

.sc-head {
  width: 100%; display: flex; align-items: flex-start; gap: 12px; padding: 14px 16px;
  background: transparent; border: none; text-align: left; cursor: pointer;
}
.sc-icon {
  width: 36px; height: 36px; border-radius: 10px; flex: 0 0 auto; display: grid; place-items: center;
  border: 1px solid;
}
.sc-title { flex: 1; min-width: 0; }
.sc-kicker { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; font-size: 8.5px; letter-spacing: 0.07em; color: var(--text-3); text-transform: uppercase; }
.sc-kicker .dot { opacity: 0.5; }
.branch-badge { padding: 1px 6px; border-radius: 4px; border: 1px solid rgba(251, 191, 36, 0.35); color: #fbbf24; font-size: 7.5px; }
.sc-title h3 { margin: 4px 0 0; font-size: 14px; color: var(--text); letter-spacing: -0.01em; }
.sc-title p { margin: 5px 0 0; font-size: 10.5px; line-height: 1.6; color: var(--text-3); }
.sc-chev { margin: 3px 0 0 auto; color: var(--text-3); flex: 0 0 auto; transition: 0.2s; }
.sc-chev.rot { transform: rotate(180deg); color: var(--cyan); }

.sc-body { padding: 0 16px 16px 64px; }
.sc-detail { margin: 0; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 11px; line-height: 1.9; color: var(--text-2); }
.sc-block { margin-top: 14px; }
.sc-label { display: flex; align-items: center; gap: 5px; font-size: 9.5px; letter-spacing: 0.05em; color: var(--text-3); }
.sc-label svg { color: var(--cyan); }
.exam-tag { margin-left: 4px; padding: 1px 5px; border-radius: 4px; font-size: 7.5px; color: #ffe1a0; border: 1px solid rgba(251, 191, 36, 0.3); }
.formula-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
.formula-card { padding: 9px 11px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025); }
.fc-name { font-size: 8.5px; color: var(--text-3); }
.fc-expr { margin-top: 4px; font-size: 10.5px; color: #9beaf7; line-height: 1.6; word-break: break-word; }
.fc-note { margin-top: 4px; font-size: 8.5px; color: var(--text-3); line-height: 1.55; }
.exam { padding: 11px 12px; border-radius: 12px; border: 1px solid rgba(251, 191, 36, 0.24); background: rgba(251, 191, 36, 0.05); }
.exam .sc-label svg { color: var(--amber); }
.exam-source { margin-top: 6px; font-size: 8.5px; color: #fbbf24; }
.exam-q { margin: 6px 0 0; font-size: 11px; line-height: 1.7; color: var(--text-2); }
.exam-a { margin: 6px 0 0; font-size: 10px; line-height: 1.7; color: var(--text-3); }
.exam-a b { display: inline-block; margin-right: 5px; color: var(--mint); font-weight: 600; }
.pitfalls { list-style: none; margin: 8px 0 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }
.pitfalls li { position: relative; padding-left: 12px; font-size: 10px; line-height: 1.7; color: var(--text-3); }
.pitfalls li::before { content: ''; position: absolute; left: 2px; top: 7px; width: 4px; height: 4px; border-radius: 50%; background: var(--rose); }
.sc-links { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 14px; padding-top: 10px; border-top: 1px dashed var(--line); }
.sc-links .chip { font-size: 8.5px; padding: 2px 7px; }

.journey-end { margin-top: 20px; padding: 18px 20px; border-radius: 16px; }
.je-head { display: flex; align-items: center; gap: 7px; font-size: 11px; color: var(--text-2); }
.je-head svg { color: var(--cyan); }
.je-flow { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 12px; }
.je-stop { padding: 3px 8px; border-radius: 6px; font-size: 9px; color: var(--text-3); border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02); }
.je-arrow { color: var(--text-3); }
.je-quote {
  margin-top: 16px; padding: 14px 16px; border-left: 2px solid rgba(34, 211, 238, 0.45);
  background: rgba(34, 211, 238, 0.045); border-radius: 0 10px 10px 0;
  font-size: 13px; line-height: 1.9; color: var(--text); letter-spacing: 0.01em;
}
.course-matrix { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.cm-card { padding: 12px 13px; border-radius: 12px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02); }
.cm-course { font-size: 11px; font-weight: 600; }
.cm-card p { margin: 6px 0 0; font-size: 10px; line-height: 1.7; color: var(--text-3); }
.cm-points { margin-top: 7px; padding-top: 7px; border-top: 1px dashed var(--line); font-size: 8.5px; color: var(--text-3); }
.je-done { display: flex; align-items: center; gap: 6px; margin-top: 16px; font-size: 9.5px; color: var(--mint); }

@media (max-width: 1180px) {
  .journey-hook { grid-template-columns: 1fr; }
  .ladder-chart { height: 210px; }
}
@media (max-width: 1080px) {
  .journey-grid { grid-template-columns: 1fr; }
  .journey-map { display: none; }
}
@media (max-width: 720px) {
  .journey-track { padding-left: 32px; }
  .track-line { left: 10px; }
  .stage-node { left: -32px; width: 24px; height: 24px; top: 20px; }
  .sc-body { padding-left: 16px; }
  .formula-grid { grid-template-columns: 1fr; }
  .course-matrix { grid-template-columns: 1fr; }
}
</style>
