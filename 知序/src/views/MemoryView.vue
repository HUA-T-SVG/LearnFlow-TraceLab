<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Layers, Flame, Clock, Check, RotateCcw, Zap, Plus, Sparkles, Brain,
  TrendingUp, CalendarClock, ChevronRight, CircleCheck, TimerReset, Target, ArrowRight
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import { useAppStore } from '@/stores/app'
import { previewSchedule, retentionRate } from '@/engine/fsrs'
import { masteryLabel } from '@/engine/localAi'
import { intervalLabel, relativeTime, dateLabel, weekdayLabel, pct } from '@/utils/format'
import { useEChart, chartTooltip, axisLabel, splitLine } from '@/utils/chart'
import type { Flashcard } from '@/types'

const store = useAppStore()
const router = useRouter()

const sprint = ref(false)
const flipped = ref(false)
const sessionTotal = ref(0)
const reviewed = ref(0)
const memoryEl = ref<HTMLElement>()

const queue = computed(() => store.dueList)
const current = computed<Flashcard | undefined>(() => queue.value[0])
const previews = computed(() => current.value ? previewSchedule(current.value, new Date(), sprint.value ? 0.65 : 1) : [])
const retention = computed(() => retentionRate(store.db.flashcards, store.db.reviewLogs))
const totalCards = computed(() => store.db.flashcards.length)
const errorCards = computed(() => store.db.flashcards.filter(f => f.sourceType === 'attempt').length)
const progress = computed(() => {
  const remain = queue.value.length
  return sessionTotal.value ? Math.min(1, reviewed.value / Math.max(1, reviewed.value + remain)) : 0
})

const stateLabel: Record<number, string> = { 0: '新建', 1: '学习中', 2: '复习中', 3: '重学' }

const retrievability = computed(() => {
  if (!current.value) return 0
  const elapsed = current.value.lastReviewAt
    ? (Date.now() - new Date(current.value.lastReviewAt).getTime()) / 86400000
    : 1
  return Math.exp(-Math.max(0.05, elapsed) / Math.max(0.2, current.value.stability)) * 100
})

const nextDueText = computed(() => {
  const future = store.db.flashcards
    .map(f => new Date(f.dueAt).getTime())
    .filter(t => t > Date.now())
    .sort((a, b) => a - b)[0]
  if (!future) return '暂无后续排程'
  const days = (future - Date.now()) / 86400000
  return `${intervalLabel(days)}后`
})

const heat = computed(() => {
  const stats = store.last14
  const max = Math.max(1, ...stats.map(s => s.reviewCount))
  return stats.map(s => ({ ...s, intensity: s.reviewCount / max }))
})

const previewLabel = (r: number) => ({ 1: '忘记', 2: '困难', 3: '一般', 4: '简单' }[r])

function flip() { flipped.value = !flipped.value }

function rate(r: 1 | 2 | 3 | 4) {
  if (!current.value) return
  if (!flipped.value) { ElMessage.warning('先翻面看答案，再给出自评'); return }
  store.reviewCard(current.value.id, r, sprint.value ? 0.65 : 1)
  reviewed.value += 1
  flipped.value = false
  if (store.dueList.length === 0) {
    ElMessage.success(`今日复习完成 · 共 ${reviewed.value} 张，记忆留存率 ${(retention.value * 100).toFixed(0)}%`)
  }
}

function addNewCards() {
  const weak = store.weakKps.slice(0, 3)
  weak.forEach(k => store.addCardFromKp(k.id))
  sessionTotal.value = Math.max(sessionTotal.value, reviewed.value + store.dueList.length)
  ElMessage.success(`已从最薄弱知识点生成 ${weak.length} 张新卡`)
}

function onKey(e: KeyboardEvent) {
  if (!current.value) return
  if (e.code === 'Space') { e.preventDefault(); flip() }
  if (flipped.value && ['1', '2', '3', '4'].includes(e.key)) {
    e.preventDefault()
    rate(Number(e.key) as 1 | 2 | 3 | 4)
  }
}

watch(() => current.value?.id, () => { flipped.value = false })

onMounted(() => {
  sessionTotal.value = queue.value.length
  window.addEventListener('keydown', onKey)
})
onUnmounted(() => window.removeEventListener('keydown', onKey))

useEChart(memoryEl, () => {
  const s = current.value?.stability || 6
  const days = Array.from({ length: 31 }, (_, i) => i)
  const data = days.map(d => Number((Math.exp(-d / Math.max(1, s)) * 100).toFixed(1)))
  return {
    tooltip: { ...chartTooltip, trigger: 'axis', valueFormatter: (v: any) => `${v}%` },
    grid: { left: 34, right: 16, top: 18, bottom: 24 },
    xAxis: { type: 'category', data: days.map(d => `${d}d`), axisLabel: { ...axisLabel, interval: 4 }, axisLine: { lineStyle: { color: 'rgba(122,170,255,0.14)' } }, axisTick: { show: false } },
    yAxis: { type: 'value', max: 100, axisLabel: { ...axisLabel, formatter: '{value}%' }, splitLine, axisLine: { show: false } },
    series: [{
      type: 'line', smooth: true, symbol: 'none', data,
      lineStyle: { color: '#22d3ee', width: 2 },
      areaStyle: {
        color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(34,211,238,0.28)' }, { offset: 1, color: 'rgba(34,211,238,0)' }] }
      },
      markLine: {
        silent: true, symbol: 'none',
        lineStyle: { color: 'rgba(251,191,36,0.5)', type: 'dashed' },
        label: { color: '#fbbf24', fontSize: 9, formatter: '90% 阈值' },
        data: [{ yAxis: 90 }]
      }
    }]
  }
}, () => current.value?.stability)
</script>

<template>
  <div class="memory-page">
    <PageHeader
      eyebrow="FSRS MEMORY ENGINE"
      title="记忆引擎"
      desc="解决「学了会忘」：每张卡维护稳定度、难度与可提取性，到期队列每天自动生成，错题自动转为复习素材。"
    >
      <template #actions>
        <div class="sprint-toggle" :class="{ on: sprint }" @click="sprint = !sprint">
          <Zap :size="14" /> 冲刺模式
          <span class="toggle-track"><i /></span>
        </div>
        <button class="btn-ghost" @click="addNewCards"><Plus :size="14" /> 生成新卡</button>
        <button class="btn-primary" @click="router.push('/quiz')"><Target :size="15" /> 去测一组</button>
      </template>
    </PageHeader>

    <div class="kpi-row">
      <div class="glass kpi reveal d1"><Layers :size="17" class="ki cyan" /><div><div class="stat-value">{{ queue.length }}</div><div class="stat-label">今日到期</div></div><span class="chip amber" v-if="queue.length">待复习</span></div>
      <div class="glass kpi reveal d2"><TrendingUp :size="17" class="ki mint" /><div><div class="stat-value">{{ (retention * 100).toFixed(0) }}%</div><div class="stat-label">记忆留存率</div></div><span class="chip mint">FSRS</span></div>
      <div class="glass kpi reveal d3"><Brain :size="17" class="ki violet" /><div><div class="stat-value">{{ totalCards }}</div><div class="stat-label">闪卡总量</div></div><span class="chip">错题 {{ errorCards }}</span></div>
      <div class="glass kpi reveal d4"><Flame :size="17" class="ki rose" /><div><div class="stat-value">{{ store.db.profile.streak }}</div><div class="stat-label">连续打卡</div></div><span class="chip rose">天</span></div>
    </div>

    <div class="mem-grid">
      <div class="glass review-card reveal d2">
        <div class="review-top">
          <div class="rt-left">
            <span class="chip cyan"><Layers :size="11" /> 今日复习队列</span>
            <span class="mono tiny dim">{{ reviewed }} / {{ reviewed + queue.length }}</span>
          </div>
          <div class="rt-right">
            <span class="chip" v-if="sprint"><Zap :size="10" /> 间隔压缩 35%</span>
            <span class="chip">上限 20 张 / 天</span>
          </div>
        </div>
        <div class="bar" style="margin: 10px 0 18px"><i :style="{ width: pct(progress) }" /></div>

        <div v-if="current" class="review-main">
          <div class="flip-wrap" @click="flip">
            <div class="flip-inner" :class="{ flipped }">
              <div class="flip-face front">
                <div class="card-top">
                  <span class="chip" :class="current.sourceType === 'attempt' ? 'rose' : 'cyan'">
                    {{ current.sourceType === 'attempt' ? '错题转卡' : current.sourceType === 'manual' ? '手动生成' : '资料生成' }}
                  </span>
                  <span class="chip">{{ stateLabel[current.state] }}</span>
                  <span class="chip">第 {{ current.reps + 1 }} 次</span>
                  <span class="card-kp">{{ store.kp(current.knowledgeId)?.name }}</span>
                </div>
                <div class="card-question">{{ current.front }}</div>
                <div class="card-flip-hint"><RotateCcw :size="13" /> 点击卡片翻面 · 空格键</div>
              </div>
              <div class="flip-face back">
                <div class="card-top">
                  <span class="chip mint"><Check :size="10" /> 答案</span>
                  <span class="card-kp">{{ store.kp(current.knowledgeId)?.name }}</span>
                </div>
                <div class="card-answer">{{ current.back }}</div>
                <div class="card-note">
                  <Sparkles :size="11" /> 掌握度 {{ ((store.kp(current.knowledgeId)?.mastery || 0) * 100).toFixed(0) }}% · {{ masteryLabel(store.kp(current.knowledgeId)?.mastery || 0) }}
                </div>
                <div class="card-flip-hint"><RotateCcw :size="13" /> 再点一次返回问题</div>
              </div>
            </div>
          </div>

          <div class="rate-row">
            <button
              v-for="p in previews" :key="p.rating" class="rate-btn"
              :class="[`r${p.rating}`, { disabled: !flipped }]" @click="rate(p.rating)"
            >
              <span class="rb-label">{{ p.label }}</span>
              <span class="rb-interval mono">{{ intervalLabel(p.interval) }}</span>
              <span class="rb-key mono">{{ p.rating }}</span>
            </button>
          </div>
          <div class="rate-hint">
            <span>1-4 键快速自评</span>
            <span class="dim">·</span>
            <span>只会影响这张卡的稳定度，不影响其他卡片</span>
          </div>
        </div>

        <div v-else class="done-state">
          <div class="done-orb"><CircleCheck :size="40" /></div>
          <h2>今日复习完成</h2>
          <p>共复习 {{ reviewed }} 张卡，记忆留存率 {{ (retention * 100).toFixed(0) }}%。下一次到期在 <b>{{ nextDueText }}</b>。</p>
          <div class="done-stats">
            <div><span class="mono">{{ reviewed }}</span><span>本次复习</span></div>
            <div><span class="mono">{{ store.db.profile.streak }}</span><span>连续天数</span></div>
            <div><span class="mono">{{ (retention * 100).toFixed(0) }}%</span><span>留存率</span></div>
          </div>
          <div class="done-actions">
            <button class="btn-primary" @click="addNewCards"><Plus :size="14" /> 从薄弱点生成新卡</button>
            <button class="btn-ghost" @click="router.push('/quiz')"><Target :size="14" /> 做一组题检验</button>
          </div>
        </div>
      </div>

      <div class="side-col">
        <div class="glass card-pad reveal d3">
          <div class="section-head">
            <div class="sh-title">FSRS 卡片状态</div>
            <span class="chip violet"><Brain :size="11" /> 三状态量</span>
          </div>
          <div v-if="current" class="fsrs-state">
            <div class="fsrs-top">
              <div class="fsrs-kp">{{ store.kp(current.knowledgeId)?.name }}</div>
              <span class="chip" :class="current.state === 3 ? 'rose' : 'cyan'">{{ stateLabel[current.state] }}</span>
            </div>
            <div class="fsrs-metrics">
              <div class="fm"><span class="fm-v mono">{{ current.stability.toFixed(1) }}</span><span class="fm-l">稳定度 S</span></div>
              <div class="fm"><span class="fm-v mono">{{ current.difficulty.toFixed(1) }}</span><span class="fm-l">难度 D</span></div>
              <div class="fm"><span class="fm-v mono">{{ retrievability.toFixed(0) }}%</span><span class="fm-l">可提取性 R</span></div>
            </div>
            <div class="fsrs-bars">
              <div class="fb-row"><span>稳定度</span><div class="bar"><i :style="{ width: `${Math.min(100, current.stability * 4)}%` }" /></div><span class="mono">{{ current.reps }} 次</span></div>
              <div class="fb-row"><span>难度</span><div class="bar warm"><i :style="{ width: `${current.difficulty * 10}%` }" /></div><span class="mono">{{ current.lapses }} 次遗忘</span></div>
            </div>
            <div class="fsrs-note">可提取性 R = e<sup>-t/S</sup>，复习间隔越长、稳定度越低，遗忘风险越高。</div>
          </div>
          <div v-else class="empty-hint">队列为空，暂无卡片状态</div>
        </div>

        <div class="glass card-pad reveal d4">
          <div class="section-head">
            <div class="sh-title">遗忘曲线</div>
            <span class="chip cyan">未来 30 天</span>
          </div>
          <div ref="memoryEl" class="memory-chart" />
        </div>

        <div class="glass card-pad reveal d5">
          <div class="section-head">
            <div class="sh-title">队列预览</div>
            <span class="tiny dim">{{ queue.length }} 张待复习</span>
          </div>
          <div class="queue-list">
            <div v-for="(c, i) in queue.slice(0, 4)" :key="c.id" class="queue-item">
              <span class="qi-n mono">{{ i + 1 }}</span>
              <div class="qi-main">
                <div class="qi-front">{{ c.front.slice(0, 34) }}{{ c.front.length > 34 ? '…' : '' }}</div>
                <div class="qi-meta">{{ store.kp(c.knowledgeId)?.name }} · {{ c.reps }} 次复习</div>
              </div>
              <span class="chip" :class="new Date(c.dueAt) < new Date() ? 'amber' : ''">{{ relativeTime(c.dueAt) }}</span>
            </div>
            <div v-if="!queue.length" class="tiny dim" style="padding: 8px">今天的队列已清空</div>
          </div>
        </div>
      </div>
    </div>

    <div class="glass card-pad heat-card reveal d4">
      <div class="section-head">
        <div class="sh-title">近 14 天复习热力</div>
        <span class="chip mint"><Flame :size="11" /> 连续 {{ store.db.profile.streak }} 天</span>
        <div class="sh-right tiny dim">颜色越亮，复习量越大</div>
      </div>
      <div class="heat-grid">
        <div v-for="d in heat" :key="d.date" class="heat-cell" :title="`${d.date} · ${d.reviewCount} 张`">
          <i :style="{ opacity: 0.15 + d.intensity * 0.85, height: `${18 + d.intensity * 30}px` }" />
          <span class="hc-day">{{ weekdayLabel(d.date).replace('周', '') }}</span>
          <span class="hc-n mono">{{ d.reviewCount }}</span>
        </div>
      </div>
      <div class="heat-legend">
        <span>少</span>
        <i style="opacity:.2" /><i style="opacity:.45" /><i style="opacity:.7" /><i style="opacity:1" />
        <span>多</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 900px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 12px; padding: 14px 17px; }
.ki { color: var(--cyan); } .ki.mint { color: var(--mint); } .ki.violet { color: #c4b5fd; } .ki.rose { color: var(--rose); }
.kpi .stat-value { font-size: 23px; }
.kpi .chip { margin-left: auto; }

.sprint-toggle { display: inline-flex; align-items: center; gap: 8px; height: 36px; padding: 0 13px; border-radius: 11px; border: 1px solid var(--line); background: rgba(255,255,255,0.03); color: var(--text-2); font-size: 12px; cursor: pointer; }
.sprint-toggle.on { color: #ffe1a0; border-color: rgba(251,191,36,0.35); background: rgba(251,191,36,0.08); }
.toggle-track { width: 26px; height: 14px; border-radius: 20px; background: rgba(255,255,255,0.1); position: relative; }
.toggle-track i { position: absolute; top: 2px; left: 2px; width: 10px; height: 10px; border-radius: 50%; background: var(--text-3); transition: 0.2s; }
.sprint-toggle.on .toggle-track i { left: 14px; background: var(--amber); box-shadow: 0 0 8px var(--amber); }

.mem-grid { display: grid; grid-template-columns: 1fr 340px; gap: 16px; margin-top: 16px; }
@media (max-width: 1060px) { .mem-grid { grid-template-columns: 1fr; } }
.side-col { display: flex; flex-direction: column; gap: 16px; }
.review-card { padding: 18px 22px 20px; }
.review-top { display: flex; align-items: center; gap: 10px; }
.rt-left, .rt-right { display: flex; align-items: center; gap: 7px; }
.rt-right { margin-left: auto; }
.rt-right .chip, .rt-left .chip { font-size: 9.5px; }
.review-main { display: flex; flex-direction: column; }
.flip-wrap { perspective: 1400px; height: 326px; cursor: pointer; }
.flip-inner { position: relative; width: 100%; height: 100%; transition: transform 0.65s cubic-bezier(0.2, 0.8, 0.2, 1); transform-style: preserve-3d; }
.flip-inner.flipped { transform: rotateY(180deg); }
.flip-face {
  position: absolute; inset: 0; backface-visibility: hidden; border-radius: 18px; padding: 20px 24px;
  display: flex; flex-direction: column; border: 1px solid rgba(122,170,255,0.16);
  background:
    radial-gradient(600px 200px at 20% 0%, rgba(34,211,238,0.1), transparent 60%),
    linear-gradient(155deg, rgba(20,34,58,0.85), rgba(9,15,28,0.9));
  box-shadow: 0 24px 60px rgba(0,0,0,0.4);
}
.flip-face.back { transform: rotateY(180deg); border-color: rgba(45,212,191,0.22); background: radial-gradient(600px 200px at 80% 0%, rgba(45,212,191,0.1), transparent 60%), linear-gradient(155deg, rgba(16,36,48,0.86), rgba(9,15,28,0.9)); }
.card-top { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.card-top .chip { font-size: 8.5px; padding: 2px 7px; }
.card-kp { margin-left: auto; font-size: 10.5px; color: var(--text-3); }
.card-question { flex: 1; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 19px; line-height: 1.7; color: #eaf4ff; font-weight: 500; padding: 18px 10px; }
.card-answer { flex: 1; font-size: 13.5px; line-height: 1.95; color: #d5e4f8; padding: 16px 4px; white-space: pre-wrap; overflow-y: auto; }
.card-note { display: flex; align-items: center; gap: 5px; font-size: 10px; color: var(--mint); margin-bottom: 6px; }
.card-flip-hint { display: flex; align-items: center; justify-content: center; gap: 5px; font-size: 9.5px; color: var(--text-3); }

.rate-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 16px; }
.rate-btn {
  position: relative; display: flex; flex-direction: column; align-items: center; gap: 3px;
  padding: 11px 6px; border-radius: 12px; border: 1px solid var(--line); background: rgba(255,255,255,0.03);
  cursor: pointer; transition: 0.2s; color: var(--text-2);
}
.rate-btn:hover { transform: translateY(-2px); }
.rate-btn.disabled { opacity: 0.4; cursor: not-allowed; transform: none; }
.rb-label { font-size: 12px; }
.rb-interval { font-size: 9px; color: var(--text-3); }
.rb-key { position: absolute; top: 5px; right: 7px; font-size: 8px; color: var(--text-3); opacity: 0.7; }
.rate-btn.r1:hover { border-color: rgba(251,113,133,0.45); background: rgba(251,113,133,0.08); color: #ffb8c4; }
.rate-btn.r2:hover { border-color: rgba(251,191,36,0.45); background: rgba(251,191,36,0.08); color: #ffe1a0; }
.rate-btn.r3:hover { border-color: rgba(34,211,238,0.45); background: rgba(34,211,238,0.08); color: #9beaf7; }
.rate-btn.r4:hover { border-color: rgba(45,212,191,0.45); background: rgba(45,212,191,0.08); color: #9df3e7; }
.rate-hint { display: flex; justify-content: center; gap: 6px; font-size: 9px; color: var(--text-3); margin-top: 10px; }

.done-state { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 46px 10px 34px; }
.done-orb { width: 86px; height: 86px; border-radius: 50%; display: grid; place-items: center; color: var(--mint); background: rgba(45,212,191,0.1); border: 1px solid rgba(45,212,191,0.3); box-shadow: 0 0 40px rgba(45,212,191,0.18); }
.done-state h2 { font-size: 22px; margin: 20px 0 0; }
.done-state p { font-size: 12px; color: var(--text-2); margin: 9px 0 0; max-width: 420px; line-height: 1.8; }
.done-state b { color: #9df3e7; }
.done-stats { display: flex; gap: 30px; margin-top: 22px; }
.done-stats > div { display: flex; flex-direction: column; gap: 3px; }
.done-stats .mono { font-size: 20px; color: var(--text); }
.done-stats span:last-child { font-size: 9.5px; color: var(--text-3); }
.done-actions { display: flex; gap: 8px; margin-top: 24px; }

.fsrs-state { margin-top: 4px; }
.fsrs-top { display: flex; align-items: center; justify-content: space-between; }
.fsrs-kp { font-size: 12.5px; color: var(--text); }
.fsrs-metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 12px; }
.fm { text-align: center; padding: 9px 3px; border-radius: 9px; background: rgba(255,255,255,0.03); border: 1px solid var(--line); }
.fm-v { display: block; font-size: 16px; color: #dff8ff; }
.fm-l { display: block; font-size: 8.5px; color: var(--text-3); margin-top: 2px; }
.fsrs-bars { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
.fb-row { display: grid; grid-template-columns: 38px 1fr 58px; align-items: center; gap: 7px; font-size: 9.5px; color: var(--text-3); }
.fb-row .mono { text-align: right; }
.fb-row .bar { height: 4px; }
.fsrs-note { font-size: 9px; color: var(--text-3); line-height: 1.65; margin-top: 10px; padding-top: 9px; border-top: 1px dashed var(--line); }
.memory-chart { height: 170px; }
.queue-list { display: flex; flex-direction: column; gap: 2px; }
.queue-item { display: flex; align-items: center; gap: 8px; padding: 7px 4px; }
.qi-n { width: 16px; font-size: 9px; color: var(--cyan); }
.qi-main { flex: 1; min-width: 0; }
.qi-front { font-size: 10px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.qi-meta { font-size: 8.5px; color: var(--text-3); margin-top: 2px; }
.queue-item .chip { font-size: 8px; padding: 1px 6px; }

.heat-card { margin-top: 16px; }
.heat-grid { display: flex; gap: 9px; align-items: flex-end; height: 86px; padding: 4px 4px 0; }
.heat-cell { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; justify-content: flex-end; }
.heat-cell i { display: block; width: 100%; max-width: 34px; border-radius: 5px 5px 2px 2px; background: linear-gradient(180deg, #22d3ee, #6366f1); }
.hc-day { font-size: 8.5px; color: var(--text-3); }
.hc-n { font-size: 8px; color: var(--text-3); }
.heat-legend { display: flex; align-items: center; gap: 5px; justify-content: flex-end; margin-top: 8px; font-size: 8.5px; color: var(--text-3); }
.heat-legend i { width: 10px; height: 10px; border-radius: 2px; background: #22d3ee; }
</style>
