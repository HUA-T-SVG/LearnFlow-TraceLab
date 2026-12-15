<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Network, Search, RefreshCw, Sparkles, ListChecks, Plus, BookOpen, ArrowRight,
  GitBranch, Layers, Target, ChevronRight, CircleDot, Flame, Route, X
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import MasteryRing from '@/components/MasteryRing.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import { useAppStore } from '@/stores/app'
import { masteryColor, masteryLabel } from '@/engine/localAi'
import { useEChart, chartTooltip } from '@/utils/chart'
import type { EChartsOption, GraphSeriesOption } from 'echarts'
import type { Citation, KnowledgePoint } from '@/types'
import { pct } from '@/utils/format'

const store = useAppStore()
const router = useRouter()
const route = useRoute()

const graphEl = ref<HTMLElement>()
const search = ref('')
const chapter = ref('all')
const showPrereq = ref(true)
const layoutMode = ref<'force' | 'circular'>('force')
const selectedId = ref<string>('kp-sp')
const citeOpen = ref(false)

const selected = computed<KnowledgePoint | undefined>(() => store.kp(selectedId.value))
const chapterLeaves = computed(() => store.chapterMastery)

const stats = computed(() => {
  const leaves = store.leaves
  const avg = leaves.reduce((s, k) => s + k.mastery, 0) / Math.max(1, leaves.length)
  const weak = leaves.filter(k => k.mastery < 0.35).length
  return { nodes: store.db.kps.length, edges: store.db.edges.length, avg, weak }
})

const visibleKps = computed(() => {
  let list = store.db.kps
  if (chapter.value !== 'all') {
    const root = store.db.kps.find(k => k.id === chapter.value)
    if (root) list = [root, ...store.db.kps.filter(k => k.parentId === root.id)]
  }
  if (search.value.trim()) {
    const q = search.value.trim()
    const matched = new Set(list.filter(k => k.name.includes(q) || k.summary.includes(q)).map(k => k.id))
    list = list.filter(k => matched.has(k.id) || (k.level === 3 && matched.has(k.parentId)) || k.level === 1)
  }
  return list
})

const visibleEdges = computed(() => {
  const ids = new Set(visibleKps.value.map(k => k.id))
  return store.db.edges.filter(e => ids.has(e.from) && ids.has(e.to) && (showPrereq.value || e.relation === 'contains'))
})

const related = computed(() => {
  if (!selected.value) return []
  const id = selected.value.id
  const out: Array<{ kp: KnowledgePoint; rel: string }> = []
  store.db.edges.forEach(e => {
    if (e.relation === 'contains') return
    if (e.from === id) {
      const kp = store.kp(e.to)
      if (kp) out.push({ kp, rel: e.relation === 'prerequisite' ? '前置 → 后继' : e.relation === 'contrast' ? '对比' : '并列' })
    } else if (e.to === id) {
      const kp = store.kp(e.from)
      if (kp) out.push({ kp, rel: e.relation === 'prerequisite' ? '依赖前置' : e.relation === 'contrast' ? '对比' : '并列' })
    }
  })
  return out.slice(0, 5)
})

const sourceChunks = computed(() => {
  if (!selected.value) return []
  return store.db.chunks.filter(c => c.kpIds.includes(selected.value!.id)).slice(0, 3)
})

const citations = computed<Citation[]>(() => sourceChunks.value.map(c => ({
  chunkId: c.id,
  materialId: c.materialId,
  materialTitle: store.material(c.materialId)?.title || '资料',
  page: c.page,
  heading: c.heading,
  quote: c.content.slice(0, 150)
})))

const pathRecommend = computed(() => {
  const ids = ['kp-graph-store', 'kp-graph-traverse', 'kp-sp', 'kp-topo']
  return ids.map(id => store.kp(id)).filter(Boolean) as KnowledgePoint[]
})

function nodeColor(k: KnowledgePoint) {
  if (k.level === 1) return '#123252'
  return masteryColor(k.mastery)
}

function buildOption(): EChartsOption {
  const nodes = visibleKps.value.map(k => ({
    id: k.id,
    name: k.name,
    value: k.mastery,
    symbolSize: k.level === 1 ? 44 : 12 + k.importance * 20 + (k.mastery < 0.3 ? 5 : 0),
    category: k.level === 1 ? 0 : 1,
    itemStyle: {
      color: k.level === 1 ? 'rgba(24, 52, 84, 0.95)' : masteryColor(k.mastery),
      borderColor: k.id === selectedId.value ? '#eafcff' : (k.level === 1 ? 'rgba(34,211,238,0.7)' : 'rgba(255,255,255,0.18)'),
      borderWidth: k.id === selectedId.value ? 3 : (k.level === 1 ? 2 : 1),
      shadowBlur: k.mastery < 0.3 ? 16 : 6,
      shadowColor: k.mastery < 0.3 ? 'rgba(251,113,133,0.55)' : 'rgba(34,211,238,0.18)'
    },
    label: {
      show: k.level === 1 || k.mastery < 0.42 || k.importance >= 0.85,
      color: k.level === 1 ? '#bff3ff' : '#cfe0f7',
      fontSize: k.level === 1 ? 12 : 9.5,
      fontWeight: k.level === 1 ? 600 : 400,
      formatter: k.level === 1 ? k.name : `${k.name}\n${(k.mastery * 100).toFixed(0)}%`
    },
    data: k
  }))

  const links = visibleEdges.value.map<GraphSeriesOption['links'][number]>(e => ({
    source: e.from,
    target: e.to,
    lineStyle: {
      color: e.relation === 'prerequisite'
        ? 'rgba(139,92,246,0.4)'
        : e.relation === 'contrast'
          ? 'rgba(251,191,36,0.32)'
          : e.relation === 'parallel'
            ? 'rgba(45,212,191,0.3)'
            : 'rgba(96,140,210,0.16)',
      width: e.relation === 'contains' ? 1 : 1.3,
      type: e.relation === 'prerequisite' ? 'dashed' : e.relation === 'contrast' ? 'dotted' : 'solid',
      curveness: e.relation === 'contains' ? 0 : 0.12
    },
    symbol: e.relation === 'prerequisite' ? ['none', 'arrow'] : 'none',
    symbolSize: 5
  }))

  return {
    backgroundColor: 'transparent',
    tooltip: {
      ...chartTooltip,
      formatter: (p: any) => {
        const k: KnowledgePoint = p.data?.data
        if (!k) return p.name
        return `<div style="font-size:12px;font-weight:600;margin-bottom:4px">${k.name}</div>
          <div style="font-size:10px;color:#9db0cf;line-height:1.7;max-width:210px">${k.summary}</div>
          <div style="margin-top:6px;font-size:10px;color:#8ef2ff">掌握度 ${(k.mastery * 100).toFixed(0)}% · 重要度 ${(k.importance * 100).toFixed(0)}%</div>`
      }
    },
    series: [{
      type: 'graph',
      layout: layoutMode.value,
      circular: { rotateLabel: true },
      force: { repulsion: 320, edgeLength: [46, 130], gravity: 0.1, friction: 0.16 },
      roam: true,
      draggable: true,
      emphasis: { focus: 'adjacency', lineStyle: { width: 2.4 } },
      label: { position: 'bottom', distance: 5 },
      edgeSymbol: ['none', 'none'],
      lineStyle: { opacity: 1 },
      categories: [{ name: '章节' }, { name: '知识点' }],
      data: nodes,
      links
    }]
  }
}

const chartApi = useEChart(graphEl, buildOption, () => [visibleKps.value, visibleEdges.value, selectedId.value, layoutMode.value, showPrereq.value])

onMounted(() => {
  nextTick(() => {
    const chart = chartApi.getChart()
    chart?.on('click', (p: any) => {
      if (p.dataType === 'node' && p.data?.id) selectNode(p.data.id)
    })
    const q = route.query.kp as string
    if (q && store.kp(q)) selectNode(q)
  })
})

watch(() => route.query.kp, v => {
  if (v && store.kp(String(v))) selectNode(String(v))
})

function selectNode(id: string) {
  selectedId.value = id
}
function goTutor() {
  if (selected.value) router.push({ path: '/tutor', query: { kp: selected.value.id } })
}
function goQuiz() {
  if (selected.value) router.push({ path: '/quiz', query: { kp: selected.value.id } })
}
function addCard() {
  if (!selected.value) return
  store.addCardFromKp(selected.value.id)
  ElMessage.success(`「${selected.value.name}」已加入闪卡队列`)
}
function resetLayout() {
  chartApi.render()
  ElMessage.success('已重新计算力导向布局')
}
function selectChapter(id: string) {
  chapter.value = chapter.value === id ? 'all' : id
  if (chapter.value === id) selectedId.value = id
}
</script>

<template>
  <div class="graph-page">
    <PageHeader
      eyebrow="KNOWLEDGE GRAPH"
      title="知识图谱"
      desc="把一本厚书变成一张可导航的地图：前置依赖、掌握度热力与考频权重同时可见，知道自己在哪、还差哪些、先学什么。"
    >
      <template #actions>
        <button class="btn-ghost" @click="resetLayout"><RefreshCw :size="14" /> 重新布局</button>
        <button class="btn-primary" @click="goTutor"><Sparkles :size="15" /> 问最薄弱点</button>
      </template>
    </PageHeader>

    <div class="kpi-row">
      <div class="glass kpi reveal d1"><Network :size="17" class="ki cyan" /><div><div class="stat-value">{{ stats.nodes }}</div><div class="stat-label">知识节点</div></div></div>
      <div class="glass kpi reveal d2"><GitBranch :size="17" class="ki violet" /><div><div class="stat-value">{{ stats.edges }}</div><div class="stat-label">关系边</div></div></div>
      <div class="glass kpi reveal d3"><Target :size="17" class="ki mint" /><div><div class="stat-value">{{ (stats.avg * 100).toFixed(0) }}%</div><div class="stat-label">平均掌握度</div></div></div>
      <div class="glass kpi reveal d4"><Flame :size="17" class="ki rose" /><div><div class="stat-value">{{ stats.weak }}</div><div class="stat-label">薄弱节点</div></div></div>
    </div>

    <div class="chapter-filter">
      <button class="ch-btn" :class="{ on: chapter === 'all' }" @click="chapter = 'all'">全部章节</button>
      <button
        v-for="c in chapterLeaves" :key="c.id" class="ch-btn"
        :class="{ on: chapter === c.id }" @click="selectChapter(c.id)"
      >
        {{ c.chapter }}
        <span class="ch-v mono">{{ (c.avg * 100).toFixed(0) }}%</span>
      </button>
    </div>

    <div class="graph-grid">
      <div class="glass graph-card reveal d2">
        <div class="graph-toolbar">
          <div class="legend">
            <span class="lg"><i style="background:#2dd4bf" /> 已掌握</span>
            <span class="lg"><i style="background:#22d3ee" /> 巩固中</span>
            <span class="lg"><i style="background:#fbbf24" /> 薄弱</span>
            <span class="lg"><i style="background:#fb7185" /> 待攻克</span>
          </div>
          <div class="toolbar">
            <div class="mini-search">
              <Search :size="13" />
              <input v-model="search" placeholder="定位知识点…" />
              <X v-if="search" :size="12" class="clr" @click="search = ''" />
            </div>
            <button class="mode-btn" :class="{ on: showPrereq }" @click="showPrereq = !showPrereq">
              <GitBranch :size="12" /> 前置依赖
            </button>
            <button class="mode-btn" @click="layoutMode = layoutMode === 'force' ? 'circular' : 'force'">
              <CircleDot :size="12" /> {{ layoutMode === 'force' ? '力导向' : '环形' }}
            </button>
          </div>
        </div>
        <div ref="graphEl" class="graph-canvas" />
        <div class="graph-hint">
          <span><CircleDot :size="11" /> 拖拽节点可调整布局 · 滚轮缩放 · 点击查看详情</span>
          <span class="mono">FORCE · {{ visibleKps.length }} NODES / {{ visibleEdges.length }} EDGES</span>
        </div>
      </div>

      <div class="detail-col">
        <div v-if="selected" class="glass card-pad detail-card reveal d3">
          <div class="dc-head">
            <div class="dc-badge" :style="{ background: `${nodeColor(selected)}22`, borderColor: `${nodeColor(selected)}55`, color: nodeColor(selected) }">
              <component :is="selected.level === 1 ? Layers : Network" :size="16" />
            </div>
            <div>
              <div class="dc-chapter">{{ selected.chapter }} · {{ selected.level === 1 ? '章节' : '知识点' }}</div>
              <div class="dc-name">{{ selected.name }}</div>
            </div>
            <span class="chip" :class="selected.mastery < 0.35 ? 'rose' : selected.mastery < 0.6 ? 'amber' : 'mint'" style="margin-left:auto">
              {{ masteryLabel(selected.mastery) }}
            </span>
          </div>

          <div class="dc-mastery">
            <MasteryRing :value="selected.mastery" :size="104" :stroke="8" label="掌握度" />
            <div class="dc-metrics">
              <div class="dm-row"><span>难度系数</span><span class="mono">{{ selected.difficulty.toFixed(2) }}</span></div>
              <div class="dm-row"><span>考频权重</span><span class="mono">{{ selected.importance.toFixed(2) }}</span></div>
              <div class="dm-row"><span>来源页码</span><span class="mono">P{{ selected.pages.join(' / P') }}</span></div>
            </div>
          </div>

          <p class="dc-summary">{{ selected.summary }}</p>

          <div class="dc-block">
            <div class="dc-block-title"><GitBranch :size="12" /> 关系网络</div>
            <div class="rel-list">
              <div v-for="r in related" :key="r.kp.id + r.rel" class="rel-item" @click="selectNode(r.kp.id)">
                <span class="rel-dot" :style="{ background: masteryColor(r.kp.mastery) }" />
                <span class="rel-name">{{ r.kp.name }}</span>
                <span class="rel-type">{{ r.rel }}</span>
                <span class="mono tiny dim">{{ (r.kp.mastery * 100).toFixed(0) }}%</span>
              </div>
              <div v-if="!related.length" class="tiny dim">暂无跨章节关系</div>
            </div>
          </div>

          <div class="dc-block">
            <div class="dc-block-title"><BookOpen :size="12" /> 资料依据</div>
            <div v-for="(c, i) in sourceChunks" :key="c.id" class="src-item" @click="citeOpen = true">
              <span class="src-num mono">{{ i + 1 }}</span>
              <div class="src-body">
                <div class="src-title">{{ c.heading }}</div>
                <div class="src-meta">{{ store.material(c.materialId)?.title }} · P{{ c.page }}</div>
              </div>
              <ChevronRight :size="12" class="dim" />
            </div>
            <div v-if="!sourceChunks.length" class="tiny dim">暂无绑定切片</div>
          </div>

          <div class="dc-actions">
            <button class="btn-primary" style="flex:1; justify-content:center" @click="goTutor"><Sparkles :size="14" /> AI 讲解</button>
            <button class="btn-ghost" @click="goQuiz"><ListChecks :size="14" /> 出题</button>
            <button class="btn-ghost" @click="addCard"><Plus :size="14" /> 闪卡</button>
          </div>
        </div>

        <div class="glass card-pad path-card reveal d4">
          <div class="section-head">
            <div class="sh-title">推荐攻坚路径</div>
            <span class="chip violet"><Route :size="11" /> 前置依赖</span>
          </div>
          <div class="path-list">
            <div v-for="(k, i) in pathRecommend" :key="k.id" class="path-item" @click="selectNode(k.id)">
              <span class="path-index mono">{{ i + 1 }}</span>
              <div class="path-main">
                <div class="path-name">{{ k.name }}</div>
                <div class="path-bar"><i :style="{ width: pct(k.mastery), background: masteryColor(k.mastery) }" /></div>
              </div>
              <span class="mono tiny" :style="{ color: masteryColor(k.mastery) }">{{ (k.mastery * 100).toFixed(0) }}%</span>
              <ArrowRight v-if="i < pathRecommend.length - 1" :size="12" class="dim" />
            </div>
          </div>
          <button class="btn-ghost" style="width:100%; justify-content:center; margin-top:10px; height:32px" @click="router.push('/quiz')">
            <ListChecks :size="13" /> 生成图论专项
          </button>
        </div>
      </div>
    </div>

    <CitationDrawer v-model="citeOpen" :citations="citations" @locate="router.push('/materials')" />
  </div>
</template>

<style scoped>
.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 900px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 12px; padding: 14px 17px; }
.ki { color: var(--cyan); }
.ki.violet { color: #c4b5fd; } .ki.mint { color: var(--mint); } .ki.rose { color: var(--rose); }
.kpi .stat-value { font-size: 23px; }

.chapter-filter { display: flex; gap: 6px; margin: 16px 0; overflow-x: auto; padding-bottom: 2px; }
.ch-btn {
  flex: 0 0 auto; height: 32px; padding: 0 12px; border-radius: 9px; cursor: pointer;
  border: 1px solid var(--line); background: rgba(255,255,255,0.02); color: var(--text-2); font-size: 11.5px;
  display: inline-flex; align-items: center; gap: 6px; transition: 0.2s;
}
.ch-btn:hover { border-color: var(--line-strong); color: var(--text); }
.ch-btn.on { color: #9beaf7; border-color: rgba(34,211,238,0.4); background: rgba(34,211,238,0.1); }
.ch-v { font-size: 9.5px; color: var(--text-3); }

.graph-grid { display: grid; grid-template-columns: 1fr 356px; gap: 16px; }
@media (max-width: 1100px) { .graph-grid { grid-template-columns: 1fr; } }
.graph-card { padding: 14px 16px 10px; display: flex; flex-direction: column; min-height: 620px; }
.graph-toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.legend { display: flex; gap: 12px; }
.lg { display: inline-flex; align-items: center; gap: 5px; font-size: 10px; color: var(--text-3); }
.lg i { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
.graph-toolbar .toolbar { margin-left: auto; }
.mini-search { display: flex; align-items: center; gap: 6px; height: 30px; padding: 0 9px; border-radius: 8px; border: 1px solid var(--line); background: rgba(10,18,32,0.55); color: var(--text-3); width: 150px; }
.mini-search input { flex: 1; min-width: 0; background: transparent; border: none; outline: none; color: var(--text); font-size: 11px; }
.clr { cursor: pointer; }
.mode-btn {
  height: 30px; padding: 0 9px; border-radius: 8px; font-size: 10.5px; cursor: pointer;
  border: 1px solid var(--line); background: transparent; color: var(--text-3);
  display: inline-flex; align-items: center; gap: 5px;
}
.mode-btn.on { color: #cabffd; border-color: rgba(139,92,246,0.35); background: rgba(139,92,246,0.1); }
.graph-canvas { flex: 1; min-height: 520px; margin-top: 4px; }
.graph-hint { display: flex; align-items: center; justify-content: space-between; padding: 6px 4px 0; border-top: 1px solid var(--line); font-size: 9.5px; color: var(--text-3); }
.graph-hint span { display: inline-flex; align-items: center; gap: 5px; }

.detail-col { display: flex; flex-direction: column; gap: 16px; }
.dc-head { display: flex; align-items: center; gap: 11px; }
.dc-badge { width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center; border: 1px solid; flex: 0 0 auto; }
.dc-chapter { font-size: 9.5px; color: var(--text-3); letter-spacing: 0.05em; }
.dc-name { font-size: 16px; font-weight: 650; margin-top: 3px; }
.dc-mastery { display: flex; align-items: center; gap: 14px; margin-top: 18px; }
.dc-metrics { flex: 1; display: flex; flex-direction: column; gap: 8px; }
.dm-row { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--text-3); }
.dm-row .mono { color: var(--text-2); }
.dc-summary { font-size: 11.5px; line-height: 1.8; color: var(--text-2); margin: 16px 0 0; padding: 11px 12px; border-radius: 10px; background: rgba(255,255,255,0.03); border-left: 2px solid rgba(34,211,238,0.4); }
.dc-block { margin-top: 16px; }
.dc-block-title { display: flex; align-items: center; gap: 5px; font-size: 10.5px; color: var(--text-3); margin-bottom: 8px; }
.rel-list { display: flex; flex-direction: column; gap: 2px; }
.rel-item { display: flex; align-items: center; gap: 7px; padding: 6px 4px; border-radius: 7px; cursor: pointer; }
.rel-item:hover { background: rgba(255,255,255,0.04); }
.rel-dot { width: 5px; height: 5px; border-radius: 50%; }
.rel-name { font-size: 11px; color: var(--text-2); }
.rel-type { font-size: 9px; color: var(--text-3); margin-left: auto; }
.src-item { display: flex; align-items: center; gap: 8px; padding: 7px 6px; border-radius: 8px; cursor: pointer; }
.src-item:hover { background: rgba(34,211,238,0.05); }
.src-num { width: 17px; height: 17px; border-radius: 5px; display: grid; place-items: center; font-size: 9px; color: #9beaf7; background: rgba(34,211,238,0.12); flex: 0 0 auto; }
.src-title { font-size: 10.5px; color: var(--text-2); }
.src-meta { font-size: 9px; color: var(--text-3); margin-top: 2px; }
.dc-actions { display: flex; gap: 7px; margin-top: 18px; }
.dc-actions .btn-primary, .dc-actions .btn-ghost { height: 34px; font-size: 11.5px; }

.path-list { display: flex; flex-direction: column; gap: 8px; }
.path-item { display: flex; align-items: center; gap: 8px; cursor: pointer; padding: 4px; border-radius: 7px; }
.path-item:hover { background: rgba(255,255,255,0.03); }
.path-index { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; font-size: 9px; color: var(--cyan); border: 1px solid rgba(34,211,238,0.3); flex: 0 0 auto; }
.path-main { flex: 1; min-width: 0; }
.path-name { font-size: 11px; color: var(--text-2); }
.path-bar { height: 3px; border-radius: 3px; background: rgba(255,255,255,0.07); margin-top: 5px; overflow: hidden; }
.path-bar i { display: block; height: 100%; border-radius: 3px; }
</style>
