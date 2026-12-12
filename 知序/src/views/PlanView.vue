<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  CalendarClock, Sparkles, Play, Check, RefreshCw, AlertTriangle,
  Flame, TimerReset, Brain, ListChecks, Gauge
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import PomodoroDialog from '@/components/PomodoroDialog.vue'
import { useAppStore } from '@/stores/app'
import { dateLabel, weekdayLabel, pct, dayDiff, dateOffset } from '@/utils/format'
import type { PlanTask } from '@/types'

const store = useAppStore()
const router = useRouter()

const pomoOpen = ref(false)
const pomoTask = ref('')

const plan = computed(() => store.db.plan)
const dailyGoal = computed(() => store.db.profile.dailyMinutes)
const examDays = computed(() => dayDiff(store.db.profile.examDate))
const todayMinutes = computed(() => store.todayStat?.studyMinutes || 0)
const todayDone = computed(() => store.todayTasks.filter(t => t.status === 1).length)
const todayTotal = computed(() => store.todayTasks.length)
const todayPercent = computed(() => todayTotal.value ? todayDone.value / todayTotal.value : 0)

const totalTasks = computed(() => store.db.tasks.length)
const totalDone = computed(() => store.db.tasks.filter(t => t.status === 1).length)
const planPercent = computed(() => totalDone.value / Math.max(1, totalTasks.value))
const remainingDays = computed(() => Math.max(0, dayDiff(plan.value.endDate)))

interface DayGroup {
  date: string
  tasks: PlanTask[]
  planned: number
  actual: number
  done: number
  isToday: boolean
  isPast: boolean
}

const dayGroups = computed<DayGroup[]>(() => {
  const map = new Map<string, PlanTask[]>()
  for (const t of store.db.tasks) {
    const arr = map.get(t.date) || []
    arr.push(t)
    map.set(t.date, arr)
  }
  return [...map.entries()]
    .map(([date, tasks]) => ({
      date,
      tasks: [...tasks].sort((a, b) => a.sortNo - b.sortNo),
      planned: tasks.reduce((s, t) => s + t.estMinutes, 0),
      actual: tasks.reduce((s, t) => s + (t.actualMinutes || 0), 0),
      done: tasks.filter(t => t.status === 1).length,
      isToday: date === store.today,
      isPast: date < store.today
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
})

const boardDays = computed(() =>
  dayGroups.value.filter(g => g.date >= dateOffset(-2) && g.date <= dateOffset(5))
)

const deviation = computed(() =>
  dayGroups.value.filter(g => g.isPast).map(g => {
    const stat = store.db.dailyStats.find(d => d.date === g.date)
    const actual = stat ? stat.studyMinutes : g.actual
    const ratio = g.planned ? (actual - g.planned) / g.planned : 0
    return { date: g.date, planned: g.planned, actual, ratio }
  })
)
const deviated = computed(() => deviation.value.filter(d => Math.abs(d.ratio) >= 0.18))
const adherence = computed(() => {
  if (!deviation.value.length) return 1
  const sum = deviation.value.reduce((s, d) => s + Math.min(1, d.actual / Math.max(1, d.planned)), 0)
  return sum / deviation.value.length
})

const focusDays = computed(() => {
  const stats = store.db.dailyStats.slice(-7)
  const max = Math.max(dailyGoal.value, ...stats.map(s => s.studyMinutes))
  return stats.map(s => ({ ...s, height: Math.max(4, Math.round((s.studyMinutes / max) * 100)) }))
})
const weekFocus = computed(() => focusDays.value.reduce((s, d) => s + d.studyMinutes, 0))

const typeMeta: Record<PlanTask['type'], { label: string; tone: string }> = {
  read: { label: '精读', tone: 'cyan' },
  practice: { label: '训练', tone: 'violet' },
  review: { label: '复习', tone: 'amber' },
  output: { label: '输出', tone: 'mint' }
}

function toggle(task: PlanTask) {
  const next = (task.status === 1 ? 0 : 1) as 0 | 1
  store.updateTask(task.id, next)
  if (next === 1) ElMessage.success(`完成「${task.title.slice(0, 16)}」· 专注时长已写入今日统计`)
}

function start(title?: string) {
  pomoTask.value = title || '今日学习任务 · 深度专注'
  pomoOpen.value = true
}

function replan() {
  store.regeneratePlan()
  ElMessage.success('教练 Agent 已重排今日任务：优先补齐最薄弱知识点')
}
</script>

<template>
  <div class="plan-page">
    <PageHeader
      eyebrow="ADAPTIVE PLANNER"
      title="学习规划"
      desc="规划 Agent 依据掌握度、到期记忆与执行偏差动态重排任务：计划不是一张静态表，而是随你每天状态自我修正的调度系统。"
    >
      <template #actions>
        <button class="btn-ghost" @click="router.push('/review')">
          <Gauge :size="14" /> 查看本周复盘
        </button>
        <button class="btn-primary" @click="start()">
          <Play :size="15" /> 开始今日专注
        </button>
      </template>
    </PageHeader>

    <div class="kpi-row">
      <div class="glass kpi reveal d1">
        <CalendarClock :size="18" class="ki cyan" />
        <div>
          <div class="stat-value">{{ examDays }}<span class="unit">天</span></div>
          <div class="stat-label">距 408 初试</div>
        </div>
        <span class="chip amber">冲刺期</span>
      </div>
      <div class="glass kpi reveal d2">
        <ListChecks :size="18" class="ki violet" />
        <div>
          <div class="stat-value">{{ todayDone }}<span class="unit">/{{ todayTotal }}</span></div>
          <div class="stat-label">今日任务完成</div>
        </div>
        <span class="chip" :class="todayPercent >= 1 ? 'mint' : 'cyan'">{{ pct(todayPercent) }}</span>
      </div>
      <div class="glass kpi reveal d3">
        <TimerReset :size="18" class="ki mint" />
        <div>
          <div class="stat-value">{{ todayMinutes }}<span class="unit">min</span></div>
          <div class="stat-label">今日专注 / 目标 {{ dailyGoal }} 分钟</div>
        </div>
        <span class="chip mint">{{ Math.min(100, Math.round(todayMinutes / dailyGoal * 100)) }}%</span>
      </div>
      <div class="glass kpi reveal d4">
        <Flame :size="18" class="ki rose" />
        <div>
          <div class="stat-value">{{ store.db.profile.streak }}<span class="unit">天</span></div>
          <div class="stat-label">连续打卡</div>
        </div>
        <span class="chip rose">保持中</span>
      </div>
    </div>

    <!-- 周计划看板 -->
    <div class="glass card-pad board-card reveal d2">
      <div class="section-head">
        <div class="sh-title">自适应周计划看板</div>
        <span class="chip cyan"><Sparkles :size="11" /> 教练 Agent 排序</span>
        <div class="sh-right">
          <span class="tiny dim">{{ totalDone }}/{{ totalTasks }} 项累计完成</span>
          <span class="mono tiny" style="color: var(--cyan)">{{ pct(planPercent) }}</span>
        </div>
      </div>

      <div class="board">
        <div v-for="day in boardDays" :key="day.date" class="day-col" :class="{ today: day.isToday, past: day.isPast }">
          <div class="dc-head">
            <div class="dc-date">
              <span class="dc-wd">{{ weekdayLabel(day.date) }}</span>
              <span class="dc-day mono">{{ dateLabel(day.date) }}</span>
            </div>
            <span v-if="day.isToday" class="chip cyan">今天</span>
            <span v-else-if="day.done === day.tasks.length" class="chip mint"><Check :size="10" /></span>
          </div>
          <div class="dc-stat">
            <span>{{ day.done }}/{{ day.tasks.length }} 项</span>
            <span>{{ day.planned }} min</span>
          </div>
          <div class="bar"><i :style="{ width: pct(day.done / Math.max(1, day.tasks.length)) }" /></div>

          <div class="dc-tasks">
            <div
              v-for="task in day.tasks" :key="task.id" class="task-card"
              :class="{ done: task.status === 1 }"
            >
              <button class="tc-check" :class="{ on: task.status === 1 }" @click="toggle(task)">
                <Check v-if="task.status === 1" :size="11" :stroke-width="3" />
              </button>
              <div class="tc-body">
                <div class="tc-title">{{ task.title }}</div>
                <div class="tc-meta">
                  <i class="tone-dot" :class="typeMeta[task.type].tone" />
                  {{ typeMeta[task.type].label }} · {{ task.estMinutes }}min
                </div>
              </div>
              <button class="tc-play" title="开始专注" @click="start(task.title)">
                <Play :size="11" />
              </button>
            </div>
            <div v-if="!day.tasks.length" class="dc-empty">休息日</div>
          </div>
        </div>
      </div>
    </div>

    <div class="bottom-grid">
      <!-- AI 计划摘要 -->
      <div class="glass card-pad plan-card reveal d3">
        <div class="ps-top">
          <div class="ai-orb ps-orb" />
          <div>
            <div class="ps-title">{{ plan.title }}</div>
            <div class="tiny dim">{{ plan.generatedBy === 'ai' ? '教练 Agent 生成 · 每日 06:00 自动校准' : '手动创建' }}</div>
          </div>
          <span class="chip mint ps-chip"><Brain :size="11" /> AI PLAN</span>
        </div>
        <p class="ps-goal">{{ plan.goal }}</p>
        <div class="ps-progress">
          <div class="ps-row">
            <span>整体完成度</span>
            <span class="mono">{{ pct(planPercent) }}</span>
          </div>
          <div class="bar"><i :style="{ width: pct(planPercent) }" /></div>
          <div class="ps-sub">
            <span>{{ totalDone }} / {{ totalTasks }} 项任务</span>
            <span>距计划结束 {{ remainingDays }} 天</span>
          </div>
        </div>
        <div class="ps-stats">
          <div><span class="mono">{{ dailyGoal }}</span><span>每日目标 / 分钟</span></div>
          <div><span class="mono">{{ Math.round(adherence * 100) }}%</span><span>平均执行率</span></div>
          <div><span class="mono">{{ examDays }}</span><span>距考试 / 天</span></div>
        </div>
        <button class="btn-ghost ps-btn" @click="replan"><RefreshCw :size="13" /> AI 重排今日计划</button>
      </div>

      <!-- 执行偏差 -->
      <div class="glass card-pad dev-card reveal d4">
        <div class="section-head">
          <div class="sh-title">执行偏差检测</div>
          <span class="chip amber"><AlertTriangle :size="11" /> PLAN DRIFT</span>
        </div>
        <div v-if="deviated.length" class="dev-list">
          <div v-for="d in deviated" :key="d.date" class="dev-item">
            <div class="dev-left">
              <div class="dev-date">{{ dateLabel(d.date) }} · {{ weekdayLabel(d.date) }}</div>
              <div class="tiny dim">计划 {{ d.planned }} min · 实际 {{ d.actual }} min</div>
            </div>
            <span class="chip" :class="d.ratio < 0 ? 'rose' : 'mint'">
              {{ d.ratio < 0 ? '滞后' : '超前' }} {{ Math.abs(Math.round(d.ratio * 100)) }}%
            </span>
          </div>
        </div>
        <div v-else class="dev-ok">
          <div class="dev-ok-icon"><Check :size="18" :stroke-width="3" /></div>
          <div>
            <div class="dev-ok-t">计划执行稳定</div>
            <div class="tiny dim">过去 {{ deviation.length }} 天偏差均低于 18%，暂不需要重排。</div>
          </div>
        </div>
        <div class="dev-note">
          <Sparkles :size="12" />
          <span>偏差超过 18% 会触发热重排：未完成任务自动顺延，并把最薄弱知识点前置到黄金时段。</span>
        </div>
        <button class="btn-ghost dev-btn" @click="replan"><RefreshCw :size="12" /> 立即重排</button>
      </div>

      <!-- 专注统计 -->
      <div class="glass card-pad focus-card reveal d5">
        <div class="section-head">
          <div class="sh-title">近 7 天专注</div>
          <span class="chip mint">{{ Math.floor(weekFocus / 60) }}h {{ weekFocus % 60 }}m</span>
        </div>
        <div class="focus-chart">
          <div v-for="d in focusDays" :key="d.date" class="fc-col" :class="{ today: d.date === store.today }">
            <span class="fc-v mono">{{ d.studyMinutes }}</span>
            <div class="fc-bar"><i :style="{ height: `${d.height}%` }" /></div>
            <span class="fc-d">{{ weekdayLabel(d.date).replace('周', '') }}</span>
          </div>
        </div>
        <div class="focus-foot">
          <span><Flame :size="11" /> 今日 {{ todayMinutes }} 分钟</span>
          <button class="fc-start" @click="start('加练 25 分钟 · 深度专注')">
            <Play :size="11" /> 加练一段
          </button>
        </div>
      </div>
    </div>

    <PomodoroDialog v-model="pomoOpen" :task-title="pomoTask" @complete="() => {}" />
  </div>
</template>

<style scoped>
.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 980px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 12px; padding: 14px 17px; }
.ki { color: var(--cyan); flex: 0 0 auto; }
.ki.mint { color: var(--mint); } .ki.violet { color: #c4b5fd; } .ki.rose { color: var(--rose); }
.kpi .stat-value { font-size: 23px; }
.kpi .unit { font-size: 10px; color: var(--text-3); margin-left: 3px; font-family: var(--font-sans); }
.kpi .chip { margin-left: auto; font-size: 9.5px; }

.board-card { margin-top: 16px; }
.board {
  display: flex; gap: 10px; overflow-x: auto; padding: 2px 2px 10px;
  scrollbar-width: thin;
}
.day-col {
  flex: 1 1 0; min-width: 148px;
  border-radius: 14px; border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.018);
  padding: 11px 10px 12px;
  transition: 0.25s;
  position: relative;
}
.day-col.today {
  border-color: rgba(34, 211, 238, 0.35);
  background: linear-gradient(180deg, rgba(34, 211, 238, 0.1), rgba(34, 211, 238, 0.02));
  box-shadow: 0 0 26px rgba(34, 211, 238, 0.08);
}
.day-col.today::before {
  content: ''; position: absolute; left: 12px; right: 12px; top: -1px; height: 2px;
  border-radius: 2px; background: var(--grad); box-shadow: 0 0 12px rgba(34, 211, 238, 0.7);
}
.day-col.past { opacity: 0.72; }
.dc-head { display: flex; align-items: center; gap: 5px; }
.dc-date { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.dc-wd { font-size: 11.5px; color: var(--text); font-weight: 600; }
.dc-day { font-size: 8.5px; color: var(--text-3); }
.dc-head .chip { margin-left: auto; padding: 1px 6px; font-size: 8px; height: 17px; }
.dc-stat { display: flex; justify-content: space-between; font-size: 8.5px; color: var(--text-3); margin: 7px 0 5px; }
.dc-tasks { display: flex; flex-direction: column; gap: 7px; margin-top: 9px; }
.task-card {
  display: flex; align-items: flex-start; gap: 6px; padding: 7px 7px; border-radius: 10px;
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025);
  transition: 0.2s; position: relative;
}
.task-card:hover { border-color: rgba(34, 211, 238, 0.28); background: rgba(34, 211, 238, 0.05); }
.task-card.done { opacity: 0.55; }
.task-card.done .tc-title { text-decoration: line-through; color: var(--text-3); }
.tc-check {
  width: 16px; height: 16px; margin-top: 1px; flex: 0 0 auto; border-radius: 5px; cursor: pointer;
  border: 1px solid rgba(122, 170, 255, 0.32); background: rgba(255, 255, 255, 0.03);
  display: grid; place-items: center; color: #04121a; transition: 0.2s; padding: 0;
}
.tc-check.on { background: var(--grad); border-color: transparent; box-shadow: 0 0 10px rgba(34, 211, 238, 0.4); }
.tc-body { flex: 1; min-width: 0; }
.tc-title { font-size: 10px; line-height: 1.45; color: var(--text-2); word-break: break-all; }
.tc-meta { display: flex; align-items: center; gap: 4px; font-size: 8px; color: var(--text-3); margin-top: 4px; }
.tone-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--cyan); flex: 0 0 auto; }
.tone-dot.violet { background: var(--violet); } .tone-dot.amber { background: var(--amber); } .tone-dot.mint { background: var(--mint); }
.tc-play {
  position: absolute; right: 5px; bottom: 5px; width: 18px; height: 18px; border-radius: 6px;
  display: grid; place-items: center; border: 1px solid var(--line); background: rgba(9, 16, 30, 0.9);
  color: var(--text-3); cursor: pointer; opacity: 0; transition: 0.2s; padding: 0;
}
.task-card:hover .tc-play { opacity: 1; }
.tc-play:hover { color: var(--cyan); border-color: rgba(34, 211, 238, 0.4); }
.dc-empty { font-size: 9px; color: var(--text-3); text-align: center; padding: 16px 0; border: 1px dashed var(--line); border-radius: 9px; }

.bottom-grid { display: grid; grid-template-columns: 1.15fr 1fr 0.9fr; gap: 16px; margin-top: 16px; }
@media (max-width: 1180px) { .bottom-grid { grid-template-columns: 1fr 1fr; } }
@media (max-width: 760px) { .bottom-grid { grid-template-columns: 1fr; } }

.plan-card { display: flex; flex-direction: column; }
.ps-top { display: flex; align-items: center; gap: 11px; }
.ps-orb { width: 36px; height: 36px; flex: 0 0 auto; }
.ps-orb::before { inset: -5px; } .ps-orb::after { inset: -10px; }
.ps-title { font-size: 13.5px; font-weight: 650; }
.ps-chip { margin-left: auto; }
.ps-goal { font-size: 12px; line-height: 1.75; color: var(--text-2); margin: 13px 0 0; }
.ps-progress { margin-top: 15px; }
.ps-row { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--text-2); margin-bottom: 7px; }
.ps-sub { display: flex; justify-content: space-between; font-size: 9px; color: var(--text-3); margin-top: 6px; }
.ps-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; margin-top: 15px; }
.ps-stats > div { padding: 9px 4px; border-radius: 10px; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line); text-align: center; display: flex; flex-direction: column; gap: 2px; }
.ps-stats .mono { font-size: 16px; color: #dff8ff; }
.ps-stats span:last-child { font-size: 8px; color: var(--text-3); }
.ps-btn { justify-content: center; margin-top: auto; width: 100%; font-size: 11.5px; }
.plan-card .ps-btn { margin-top: 16px; }

.dev-list { display: flex; flex-direction: column; gap: 9px; }
.dev-item { display: flex; align-items: center; gap: 8px; padding: 9px 10px; border-radius: 11px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025); }
.dev-left { flex: 1; min-width: 0; }
.dev-date { font-size: 11.5px; color: var(--text); }
.dev-item .chip { font-size: 9px; padding: 2px 7px; }
.dev-ok { display: flex; align-items: center; gap: 11px; padding: 12px; border-radius: 12px; border: 1px solid rgba(45, 212, 191, 0.22); background: rgba(45, 212, 191, 0.06); }
.dev-ok-icon { width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; flex: 0 0 auto; color: #04121a; background: var(--mint); box-shadow: 0 0 18px rgba(45, 212, 191, 0.35); }
.dev-ok-t { font-size: 12px; color: #c8fff5; }
.dev-note { display: flex; align-items: flex-start; gap: 7px; font-size: 9.5px; line-height: 1.65; color: var(--text-3); margin-top: 13px; padding-top: 11px; border-top: 1px dashed var(--line); }
.dev-note svg { color: var(--cyan); flex: 0 0 auto; margin-top: 1px; }
.dev-btn { width: 100%; justify-content: center; margin-top: 12px; font-size: 11px; }

.focus-chart { display: flex; align-items: flex-end; gap: 7px; height: 118px; margin-top: 4px; }
.fc-col { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; justify-content: flex-end; }
.fc-v { font-size: 8px; color: var(--text-3); }
.fc-bar { width: 100%; max-width: 22px; flex: 1; display: flex; align-items: flex-end; }
.fc-bar i {
  display: block; width: 100%; border-radius: 4px 4px 2px 2px; min-height: 4px;
  background: linear-gradient(180deg, rgba(34, 211, 238, 0.9), rgba(99, 102, 241, 0.18));
  box-shadow: 0 0 10px rgba(34, 211, 238, 0.12);
}
.fc-col.today .fc-bar i { background: linear-gradient(180deg, #a855f7, rgba(34, 211, 238, 0.35)); box-shadow: 0 0 12px rgba(168, 85, 247, 0.35); }
.fc-d { font-size: 8px; color: var(--text-3); }
.focus-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 13px; padding-top: 11px; border-top: 1px dashed var(--line); }
.focus-foot span { display: inline-flex; align-items: center; gap: 4px; font-size: 9.5px; color: var(--text-3); }
.focus-foot svg { color: var(--amber); }
.fc-start {
  display: inline-flex; align-items: center; gap: 4px; height: 24px; padding: 0 9px;
  border-radius: 8px; border: 1px solid rgba(34, 211, 238, 0.3); background: rgba(34, 211, 238, 0.08);
  color: #9beaf7; font-size: 9.5px; cursor: pointer; transition: 0.2s;
}
.fc-start:hover { background: rgba(34, 211, 238, 0.18); }
</style>
