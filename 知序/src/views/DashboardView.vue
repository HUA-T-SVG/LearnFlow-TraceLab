<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Play, ArrowRight, Flame, Clock, ListChecks, Target, Sparkles, TrendingUp,
  Check, Brain, CalendarClock, ShieldCheck, TimerReset, ChevronRight, Zap, Layers, Cpu
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import MasteryRing from '@/components/MasteryRing.vue'
import PomodoroDialog from '@/components/PomodoroDialog.vue'
import { useAppStore } from '@/stores/app'
import { buildInsight } from '@/engine/localAi'
import { countdownText, pct, dayDiff } from '@/utils/format'
import { useEChart, chartTooltip, axisLabel, axisLine, splitLine } from '@/utils/chart'

const router = useRouter()
const store = useAppStore()

const radarEl = ref<HTMLElement>()
const trendEl = ref<HTMLElement>()
const pomoOpen = ref(false)
const pomoTask = ref('')

const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 6) return '夜深了'
  if (h < 12) return '早上好'
  if (h < 18) return '下午好'
  return '晚上好'
})

const insight = computed(() => buildInsight(store.leaves, store.db.flashcards, store.db.dailyStats))
const doneCount = computed(() => store.todayTasks.filter(t => t.status === 1).length)
const taskPercent = computed(() => store.todayTasks.length ? doneCount.value / store.todayTasks.length : 0)
const dailyGoal = computed(() => store.db.profile.dailyMinutes)
const todayMinutes = computed(() => store.todayStat?.studyMinutes || 0)
const goalPercent = computed(() => Math.min(1, todayMinutes.value / dailyGoal.value))
const todayQuestions = computed(() => store.todayStat?.questionCount || 0)
const examText = computed(() => countdownText(store.db.profile.examDate))
const examDays = computed(() => dayDiff(store.db.profile.examDate))

const chapterStats = computed(() => store.chapterMastery)
const trendStats = computed(() => store.last14)

const typeMeta: Record<string, { label: string; tone: string }> = {
  read: { label: '精读', tone: 'cyan' },
  practice: { label: '训练', tone: 'violet' },
  review: { label: '复习', tone: 'amber' },
  output: { label: '输出', tone: 'mint' }
}

const busEvents = computed(() => {
  const latest = store.db.attempts[0]
  const latestKp = latest ? store.kp(latest.knowledgeId) : undefined
  const now = new Date()
  const t = (min: number) => {
    const d = new Date(now.getTime() - min * 60000)
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  }
  return [
    { time: t(96), icon: Layers, tone: 'cyan', title: '资料解析完成', desc: `4 份资料 · 760 个语义切片已写入向量索引` },
    { time: t(72), icon: Brain, tone: 'violet', title: '图谱 Agent 更新掌握度', desc: `「${store.weakKps[0]?.name || '最短路径'}」仍为最薄弱点，已标记为今日优先` },
    { time: t(58), icon: TimerReset, tone: 'mint', title: '记忆引擎生成复习队列', desc: `${store.dueCount} 张闪卡到期，按 FSRS 稳定度排序` },
    { time: t(35), icon: ListChecks, tone: 'amber', title: latest ? '最近一次作答已回写' : '等待首次作答', desc: latest ? `${latestKp?.name || ''} · 得分 ${latest.score} · ${latest.isCorrect ? '已掌握' : latest.wrongReason}` : '完成练习后，掌握度会实时回写' },
    { time: t(6), icon: Sparkles, tone: 'cyan', title: '教练 Agent 重排今日任务', desc: `依据掌握度与剩余 ${dailyGoal.value} 分钟生成顺序` }
  ]
})

function startTask(title: string) {
  pomoTask.value = title
  pomoOpen.value = true
}
function toggleTask(id: string, status: number) {
  store.updateTask(id, status === 1 ? 0 : 1)
  if (status !== 1 && doneCount.value + 1 === store.todayTasks.length) {
    ElMessage.success('今日闭环完成，去复盘页看看本周变化')
  }
}
function goWeak(kpId: string) {
  router.push({ path: '/quiz', query: { kp: kpId } })
}
function goTutor(kpId?: string) {
  router.push({ path: '/tutor', query: kpId ? { kp: kpId } : {} })
}

useEChart(radarEl, () => ({
  tooltip: { ...chartTooltip },
  radar: {
    indicator: chapterStats.value.map(c => ({ name: c.chapter, max: 1 })),
    radius: '64%',
    center: ['50%', '52%'],
    axisName: { color: '#9db0cf', fontSize: 10 },
    splitLine: { lineStyle: { color: 'rgba(122,170,255,0.12)' } },
    splitArea: { areaStyle: { color: ['rgba(18,30,52,0.35)', 'rgba(12,21,38,0.2)'] } },
    axisLine: { lineStyle: { color: 'rgba(122,170,255,0.12)' } }
  },
  series: [{
    type: 'radar',
    data: [
      {
        value: chapterStats.value.map(c => Number(c.avg.toFixed(2))),
        name: '当前掌握度',
        symbolSize: 4,
        lineStyle: { color: '#22d3ee', width: 2 },
        itemStyle: { color: '#22d3ee' },
        areaStyle: {
          color: {
            type: 'radial', x: 0.5, y: 0.5, r: 0.7,
            colorStops: [
              { offset: 0, color: 'rgba(34,211,238,0.34)' },
              { offset: 1, color: 'rgba(139,92,246,0.08)' }
            ]
          }
        }
      },
      {
        value: chapterStats.value.map(() => 0.8),
        name: '目标线',
        symbol: 'none',
        lineStyle: { color: 'rgba(251,191,36,0.55)', type: 'dashed', width: 1 },
        itemStyle: { color: '#fbbf24' },
        areaStyle: { opacity: 0 }
      }
    ]
  }],
  legend: {
    bottom: 0, itemWidth: 10, itemHeight: 6, icon: 'roundRect',
    textStyle: { color: '#607394', fontSize: 10 }
  }
}), () => chapterStats.value)

useEChart(trendEl, () => {
  const stats = trendStats.value
  const totalDelta = stats.reduce((s, d) => s + d.masteryDelta, 0)
  const start = Math.max(0.05, store.overallMastery * 100 - totalDelta)
  let acc = start
  const masteryLine = stats.map(d => { acc += d.masteryDelta; return Number(acc.toFixed(1)) })
  return {
    tooltip: { ...chartTooltip, trigger: 'axis' },
    grid: { left: 38, right: 42, top: 26, bottom: 26 },
    xAxis: {
      type: 'category',
      data: stats.map(d => d.date.slice(5).replace('-', '/')),
      axisLabel, axisLine, axisTick: { show: false }
    },
    yAxis: [
      { type: 'value', name: '分钟', nameTextStyle: { color: '#607394', fontSize: 9 }, axisLabel, splitLine, axisLine: { show: false } },
      { type: 'value', name: '掌握度', nameTextStyle: { color: '#607394', fontSize: 9 }, axisLabel: { ...axisLabel, formatter: '{value}%' }, splitLine: { show: false }, axisLine: { show: false }, min: 0, max: 100 }
    ],
    series: [
      {
        type: 'bar', name: '学习时长', data: stats.map(d => d.studyMinutes), barWidth: 8,
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: 'rgba(34,211,238,0.85)' }, { offset: 1, color: 'rgba(34,211,238,0.08)' }]
          }
        }
      },
      {
        type: 'line', name: '掌握度', yAxisIndex: 1, data: masteryLine, smooth: true,
        symbol: 'circle', symbolSize: 4, lineStyle: { color: '#a855f7', width: 2 },
        itemStyle: { color: '#a855f7' },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: 'rgba(168,85,247,0.18)' }, { offset: 1, color: 'rgba(168,85,247,0)' }]
          }
        }
      }
    ]
  }
}, () => [trendStats.value, store.overallMastery])

const stages = computed(() => [
  { name: '摄入', value: 1, detail: '4 份资料' },
  { name: '结构化', value: 1, detail: `${store.db.kps.length} 节点` },
  { name: '理解', value: 0.64, detail: '讲解 12 次' },
  { name: '训练', value: 0.48, detail: `${store.db.attempts.length} 次作答` },
  { name: '记忆', value: 0.72, detail: `${store.db.flashcards.length} 张卡` },
  { name: '输出', value: 0.3, detail: '本周 2 份' }
])
</script>

<template>
  <div class="dashboard">
    <PageHeader
      eyebrow="LEARNING COCKPIT"
      :title="`${greeting}，${store.db.profile.name}`"
      :desc="`${store.db.profile.target} · ${examText}。今日任务已由教练 Agent 按掌握度重新排序。`"
    >
      <template #actions>
        <button class="btn-ghost" @click="router.push('/graph')">
          <Target :size="14" /> 查看知识图谱
        </button>
        <button class="btn-primary" @click="startTask('今日学习任务 · 深度专注')">
          <Play :size="15" /> 开始专注
        </button>
      </template>
    </PageHeader>

    <div class="dash-grid">
      <!-- 状态 -->
      <div class="glass span-4 card-pad status-card reveal d1">
        <div class="section-head">
          <div class="sh-title">今日状态</div>
          <span class="chip cyan"><span class="status-dot" /> 实时</span>
        </div>
        <div class="status-top">
          <MasteryRing :value="store.overallMastery" :size="142" label="综合掌握度" sub="较上周 +7.4" />
          <div class="status-side">
            <div class="side-stat">
              <div class="ss-v mono">{{ store.db.profile.streak }}</div>
              <div class="ss-l"><Flame :size="11" /> 连续天数</div>
            </div>
            <div class="side-stat">
              <div class="ss-v mono">{{ todayMinutes }}<span>min</span></div>
              <div class="ss-l"><Clock :size="11" /> 今日专注</div>
            </div>
            <div class="side-stat">
              <div class="ss-v mono">{{ todayQuestions }}<span>题</span></div>
              <div class="ss-l"><ListChecks :size="11" /> 今日作答</div>
            </div>
          </div>
        </div>
        <div class="goal-block">
          <div class="goal-head">
            <span>今日目标 {{ dailyGoal }} 分钟</span>
            <span class="mono">{{ pct(goalPercent) }}</span>
          </div>
          <div class="bar"><i :style="{ width: pct(goalPercent) }" /></div>
        </div>
        <div class="exam-strip">
          <CalendarClock :size="15" />
          <div>
            <div class="es-t">距离 408 初试还有 {{ examDays }} 天</div>
            <div class="es-d">冲刺阶段 · 每日建议 90 分钟</div>
          </div>
          <span class="chip amber">冲刺</span>
        </div>
      </div>

      <!-- 今日任务 -->
      <div class="glass span-8 card-pad tasks-card reveal d2">
        <div class="section-head">
          <div class="sh-title">今日学习流</div>
          <span class="chip mint"><Sparkles :size="11" /> AI 已排序</span>
          <div class="sh-right">
            <span class="tiny dim">{{ doneCount }}/{{ store.todayTasks.length }} 已完成</span>
            <span class="mono tiny" style="color: var(--cyan)">{{ pct(taskPercent) }}</span>
            <button class="btn-ghost" style="height: 30px" @click="router.push('/plan')">完整计划 <ChevronRight :size="13" /></button>
          </div>
        </div>
        <div class="bar" style="margin-bottom: 12px"><i :style="{ width: pct(taskPercent) }" /></div>
        <div class="task-list">
          <div
            v-for="task in store.todayTasks" :key="task.id" class="task-item"
            :class="{ done: task.status === 1 }"
          >
            <button class="task-check" :class="{ on: task.status === 1 }" @click="toggleTask(task.id, task.status)">
              <Check v-if="task.status === 1" :size="12" :stroke-width="3" />
            </button>
            <div class="task-main">
              <div class="task-title">{{ task.title }}</div>
              <div class="task-meta">
                <span class="chip" :class="typeMeta[task.type].tone">{{ typeMeta[task.type].label }}</span>
                <span class="tiny dim"><Clock :size="10" /> {{ task.estMinutes }} 分钟</span>
                <span v-if="task.status === 1" class="tiny" style="color: var(--mint)">已完成</span>
              </div>
            </div>
            <button class="task-play" title="开始番茄钟" @click="startTask(task.title)">
              <Play :size="13" />
            </button>
          </div>
        </div>
      </div>

      <!-- 雷达 -->
      <div class="glass span-4 card-pad reveal d2">
        <div class="section-head">
          <div class="sh-title">章节掌握度</div>
          <span class="chip">雷达</span>
        </div>
        <div ref="radarEl" class="chart radar-chart" />
      </div>

      <!-- 趋势 -->
      <div class="glass span-5 card-pad reveal d3">
        <div class="section-head">
          <div class="sh-title">近 14 天学习轨迹</div>
          <span class="chip violet"><TrendingUp :size="11" /> 掌握度上行</span>
        </div>
        <div ref="trendEl" class="chart trend-chart" />
      </div>

      <!-- 薄弱点 -->
      <div class="glass span-3 card-pad reveal d3">
        <div class="section-head">
          <div class="sh-title">薄弱点雷达</div>
          <span class="tiny dim">按掌握度</span>
        </div>
        <div class="weak-list">
          <div v-for="k in store.weakKps.slice(0, 5)" :key="k.id" class="weak-item" @click="goWeak(k.id)">
            <div class="weak-top">
              <span class="weak-name">{{ k.name }}</span>
              <span class="mono weak-val">{{ (k.mastery * 100).toFixed(0) }}%</span>
            </div>
            <div class="bar warm"><i :style="{ width: `${k.mastery * 100}%` }" /></div>
            <div class="weak-meta">
              <span>{{ k.chapter }}</span>
              <span>重要度 {{ (k.importance * 100).toFixed(0) }}%</span>
            </div>
          </div>
        </div>
        <button class="btn-ghost weak-all" @click="router.push('/quiz')">
          <Zap :size="13" /> 一键生成薄弱点专项
        </button>
      </div>

      <!-- 状态总线 -->
      <div class="glass span-7 card-pad reveal d4">
        <div class="section-head">
          <div class="sh-title">学习状态总线</div>
          <span class="chip cyan"><Cpu :size="11" /> STATE BUS</span>
          <div class="sh-right tiny dim">跨会话连续性</div>
        </div>
        <div class="bus">
          <div v-for="(e, i) in busEvents" :key="i" class="bus-item">
            <div class="bus-time mono">{{ e.time }}</div>
            <div class="bus-rail">
              <div class="bus-dot" :class="e.tone"><component :is="e.icon" :size="12" /></div>
              <div v-if="i < busEvents.length - 1" class="bus-line" />
            </div>
            <div class="bus-body">
              <div class="bus-title">{{ e.title }}</div>
              <div class="bus-desc">{{ e.desc }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 教练建议 -->
      <div class="glass span-5 card-pad coach-card reveal d4">
        <div class="coach-head">
          <div class="ai-orb coach-orb" />
          <div>
            <div class="coach-title">{{ insight.title }}</div>
            <div class="tiny dim">基于掌握度、到期队列与执行偏差生成</div>
          </div>
          <span class="chip mint" style="margin-left: auto">{{ insight.tag }}</span>
        </div>
        <p class="coach-body">{{ insight.body }}</p>
        <div class="coach-actions">
          <button class="btn-primary" style="height: 34px; font-size: 12px" @click="router.push('/plan')">
            <Play :size="13" /> 开始今日 90 分钟
          </button>
          <button class="btn-ghost" style="height: 34px" @click="router.push('/memory')">
            <Layers :size="13" /> 复习 {{ store.dueCount }} 张卡
          </button>
          <button class="btn-ghost" style="height: 34px" @click="goTutor()">
            问 AI 私教 <ArrowRight :size="13" />
          </button>
        </div>
        <div class="loop-mini">
          <div class="lm-head"><span>学习闭环</span><span class="tiny dim">六阶段贯通</span></div>
          <div class="lm-stages">
            <div v-for="s in stages" :key="s.name" class="lm-stage">
              <div class="lm-dot" :style="{ opacity: 0.35 + s.value * 0.65 }" />
              <div class="lm-name">{{ s.name }}</div>
              <div class="lm-detail">{{ s.detail }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <PomodoroDialog v-model="pomoOpen" :task-title="pomoTask" @complete="() => {}" />
  </div>
</template>

<style scoped>
.dash-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 16px; }
.span-3 { grid-column: span 3; }
.span-4 { grid-column: span 4; }
.span-5 { grid-column: span 5; }
.span-7 { grid-column: span 7; }
.span-8 { grid-column: span 8; }
@media (max-width: 1180px) {
  .span-3, .span-4, .span-5 { grid-column: span 6; }
  .span-7, .span-8 { grid-column: span 12; }
}
@media (max-width: 760px) {
  .span-3, .span-4, .span-5 { grid-column: span 12; }
}

.status-top { display: flex; align-items: center; gap: 18px; margin-top: 6px; }
.status-side { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.side-stat { display: flex; align-items: baseline; justify-content: space-between; padding: 7px 0; border-bottom: 1px dashed rgba(255,255,255,0.05); }
.side-stat:last-child { border-bottom: none; }
.ss-v { font-size: 22px; color: #eaf6ff; }
.ss-v span { font-size: 10px; color: var(--text-3); margin-left: 3px; font-family: var(--font-sans); }
.ss-l { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--text-3); }
.goal-block { margin-top: 16px; }
.goal-head { display: flex; justify-content: space-between; font-size: 11px; color: var(--text-2); margin-bottom: 7px; }
.exam-strip {
  display: flex; align-items: center; gap: 11px; margin-top: 16px; padding: 12px 13px;
  border-radius: 12px; border: 1px solid rgba(251, 191, 36, 0.2); background: rgba(251, 191, 36, 0.06);
}
.exam-strip svg { color: var(--amber); }
.es-t { font-size: 12px; color: #ffe6b3; }
.es-d { font-size: 10px; color: var(--text-3); margin-top: 2px; }
.exam-strip .chip { margin-left: auto; }

.tasks-card .section-head { margin-bottom: 10px; }
.task-list { display: flex; flex-direction: column; gap: 2px; }
.task-item { display: flex; align-items: center; gap: 12px; padding: 10px 10px; border-radius: 12px; transition: 0.2s; }
.task-item:hover { background: rgba(255, 255, 255, 0.03); }
.task-item.done .task-title { color: var(--text-3); text-decoration: line-through; }
.task-check {
  width: 20px; height: 20px; border-radius: 7px; flex: 0 0 auto; cursor: pointer;
  border: 1px solid rgba(122, 170, 255, 0.3); background: rgba(255, 255, 255, 0.03);
  display: grid; place-items: center; color: #04121a; transition: 0.2s;
}
.task-check.on { background: var(--grad); border-color: transparent; box-shadow: 0 0 14px rgba(34,211,238,0.3); }
.task-main { flex: 1; min-width: 0; }
.task-title { font-size: 12.5px; color: var(--text); }
.task-meta { display: flex; align-items: center; gap: 8px; margin-top: 5px; }
.task-meta .chip { padding: 1px 7px; font-size: 9.5px; }
.task-play {
  width: 28px; height: 28px; border-radius: 9px; display: grid; place-items: center;
  border: 1px solid var(--line); background: transparent; color: var(--text-3); cursor: pointer; opacity: 0; transition: 0.2s;
}
.task-item:hover .task-play { opacity: 1; }
.task-play:hover { color: var(--cyan); border-color: rgba(34,211,238,0.4); }

.chart { width: 100%; }
.radar-chart { height: 212px; }
.trend-chart { height: 232px; }

.weak-list { display: flex; flex-direction: column; gap: 11px; }
.weak-item { cursor: pointer; padding: 4px 2px; }
.weak-top { display: flex; justify-content: space-between; align-items: baseline; }
.weak-name { font-size: 12px; color: var(--text); }
.weak-val { font-size: 11px; color: var(--text-2); }
.weak-item .bar { margin-top: 6px; height: 4px; }
.weak-meta { display: flex; justify-content: space-between; font-size: 9.5px; color: var(--text-3); margin-top: 5px; }
.weak-all { width: 100%; justify-content: center; margin-top: 14px; height: 32px; font-size: 11.5px; }

.bus { display: flex; flex-direction: column; }
.bus-item { display: grid; grid-template-columns: 46px 30px 1fr; gap: 8px; min-height: 58px; }
.bus-time { font-size: 10.5px; color: var(--text-3); padding-top: 3px; }
.bus-rail { position: relative; display: flex; justify-content: center; }
.bus-dot {
  width: 24px; height: 24px; border-radius: 8px; display: grid; place-items: center; flex: 0 0 auto;
  background: var(--cyan-soft); color: var(--cyan); border: 1px solid rgba(34, 211, 238, 0.25);
  position: relative; z-index: 1;
}
.bus-dot.violet { background: var(--violet-soft); color: #c4b5fd; border-color: rgba(139, 92, 246, 0.3); }
.bus-dot.mint { background: var(--mint-soft); color: var(--mint); border-color: rgba(45, 212, 191, 0.3); }
.bus-dot.amber { background: var(--amber-soft); color: var(--amber); border-color: rgba(251, 191, 36, 0.3); }
.bus-line { position: absolute; top: 26px; bottom: -2px; width: 1px; background: linear-gradient(180deg, rgba(34,211,238,0.3), rgba(34,211,238,0.04)); }
.bus-title { font-size: 12.5px; color: var(--text); }
.bus-desc { font-size: 10.5px; color: var(--text-3); margin-top: 4px; line-height: 1.6; }

.coach-card { display: flex; flex-direction: column; }
.coach-head { display: flex; align-items: center; gap: 12px; }
.coach-orb { width: 38px; height: 38px; flex: 0 0 auto; }
.coach-orb::before { inset: -5px; }
.coach-orb::after { inset: -10px; }
.coach-title { font-size: 14px; font-weight: 650; }
.coach-body { font-size: 12.5px; line-height: 1.85; color: var(--text-2); margin: 16px 0 0; }
.coach-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 16px; }
.loop-mini { margin-top: auto; padding-top: 18px; }
.lm-head { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--text-2); }
.lm-stages { display: flex; gap: 4px; margin-top: 10px; }
.lm-stage { flex: 1; padding: 7px 5px; border-radius: 9px; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line); text-align: center; }
.lm-dot { width: 5px; height: 5px; border-radius: 50%; margin: 0 auto 5px; background: var(--cyan); box-shadow: 0 0 8px var(--cyan); }
.lm-name { font-size: 10px; color: var(--text-2); }
.lm-detail { font-size: 8.5px; color: var(--text-3); margin-top: 2px; }
</style>
