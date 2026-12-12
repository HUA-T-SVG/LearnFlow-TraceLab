<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Sparkles, Play, ListChecks, Target, Brain, Clock, Check, X, ArrowRight,
  RefreshCw, Layers, TrendingUp, Award, TriangleAlert, Plus, BarChart3, Zap,
  ChevronRight, CircleCheck, Flame, CircleDot, TimerReset, GitBranch, SearchCheck
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import PrereqDiagnosis from '@/components/PrereqDiagnosis.vue'
import { useAppStore } from '@/stores/app'
import { pickQuestions, questionTypeLabel, masteryColor } from '@/engine/localAi'
import { diagnosePrerequisites } from '@/engine/diagnose'
import type { Question, Attempt } from '@/types'
import { pct } from '@/utils/format'
import { useEChart, chartTooltip, axisLabel, splitLine } from '@/utils/chart'

const store = useAppStore()
const route = useRoute()
const router = useRouter()

type Stage = 'setup' | 'quiz' | 'result'
const stage = ref<Stage>('setup')
const selectedKp = ref<string>('')
const count = ref(5)
const questions = ref<Question[]>([])
const index = ref(0)
const answers = ref<Record<string, string>>({})
const submitted = ref(false)
const lastAttempt = ref<Attempt | null>(null)
const results = ref<Array<{ attempt: Attempt; question: Question }>>([])
const elapsed = ref(0)
const startAt = ref(0)
const masteryBefore = ref<Record<string, number>>({})
const resultEl = ref<HTMLElement>()
const diagnosisOpen = ref(false)
const diagnosisKpId = ref('')
const diagnosisRetestable = ref(false)
const diagnosedRootId = ref('')
const retestMode = ref(false)
let timer: number | undefined

const current = computed(() => questions.value[index.value])
const currentAnswer = computed(() => current.value ? (answers.value[current.value.id] || '') : '')
const currentKp = computed(() => current.value ? store.kp(current.value.knowledgeId) : undefined)
const totalScore = computed(() => results.value.length ? Math.round(results.value.reduce((s, r) => s + r.attempt.score, 0) / results.value.length) : 0)
const correctCount = computed(() => results.value.filter(r => r.attempt.isCorrect).length)
const wrongResults = computed(() => results.value.filter(r => !r.attempt.isCorrect))

const kpOptions = computed(() => [...store.leaves].sort((a, b) => a.mastery - b.mastery))
const recentAttempts = computed(() => store.db.attempts.slice(0, 5).map(a => ({
  ...a,
  question: store.db.questions.find(q => q.id === a.questionId),
  kp: store.kp(a.knowledgeId)
})))

const rootCache = computed(() => {
  const map: Record<string, { name: string; mastery: number } | null> = {}
  wrongResults.value.forEach(r => {
    const d = diagnosePrerequisites(r.question.knowledgeId, store.db.kps, store.db.edges, store.db.attempts)
    map[r.question.knowledgeId] = d?.root ? { name: d.root.kp.name, mastery: d.root.kp.mastery } : null
  })
  return map
})

const bloomLabel: Record<number, string> = { 1: '记忆', 2: '理解', 3: '应用', 4: '分析', 5: '评价', 6: '创造' }

const summaryText = computed(() => {
  if (totalScore.value >= 85) return '这一组题掌握稳定，知识点之间的边界清晰。建议直接升档到更高 Bloom 层级，并进入下一章节。'
  if (totalScore.value >= 65) return '基础概念已经建立，但部分采分点覆盖不完整。建议按缺失要点回看资料，再做一组同难度题巩固。'
  if (totalScore.value >= 40) return '诊断出明确的薄弱环节：你能识别概念，但推导与边界条件还不稳。先回到 AI 私教做一次分层讲解，再重做错题。'
  return '这组题暴露出概念层缺口。不要继续刷题，先精读对应切片并完成闪卡复习，等掌握度回升后再测。'
})

const difficultyAvg = computed(() => {
  if (!questions.value.length) return store.kp(selectedKp.value)?.difficulty || 0.5
  return questions.value.reduce((s, q) => s + q.difficulty, 0) / questions.value.length
})

function onBlankInput(e: Event) {
  setText((e.target as HTMLInputElement).value)
}
function onShortInput(e: Event) {
  setText((e.target as HTMLTextAreaElement).value)
}

const resultChart = useEChart(resultEl, () => {
  const items = results.value.map(r => ({
    name: store.kp(r.question.knowledgeId)?.name || '知识点',
    value: r.attempt.score,
    difficulty: Math.round(r.question.difficulty * 100),
    score: r.attempt.score
  }))
  return {
    tooltip: { ...chartTooltip, trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 92, right: 30, top: 16, bottom: 20 },
    xAxis: { type: 'value', max: 100, axisLabel: { ...axisLabel, formatter: '{value}' }, splitLine, axisLine: { show: false } },
    yAxis: {
      type: 'category', data: items.map(i => i.name), axisLabel: { ...axisLabel, color: '#9db0cf' },
      axisLine: { show: false }, axisTick: { show: false }
    },
    series: [{
      type: 'bar', data: items.map(i => ({
        value: i.value,
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: i.value >= 80 ? '#2dd4bf' : i.value >= 60 ? '#22d3ee' : i.value > 0 ? '#fbbf24' : '#fb7185'
        }
      })),
      barWidth: 10,
      label: { show: true, position: 'right', formatter: '{c}', color: '#9db0cf', fontSize: 10 }
    }]
  }
}, () => results.value)

function initKp() {
  const q = route.query.kp as string
  if (q && store.kp(q)) selectedKp.value = q
  else selectedKp.value = store.weakKps[0]?.id || store.leaves[0].id
}
onMounted(initKp)

function start() {
  if (!selectedKp.value) return
  const qs = pickQuestions(store.db.questions, selectedKp.value, store.db.kps, count.value)
  if (!qs.length) { ElMessage.warning('题库暂无该知识点题目'); return }
  questions.value = qs
  index.value = 0
  answers.value = {}
  submitted.value = false
  lastAttempt.value = null
  results.value = []
  elapsed.value = 0
  startAt.value = Date.now()
  masteryBefore.value = {}
  diagnosedRootId.value = ''
  retestMode.value = false
  diagnosisOpen.value = false
  qs.forEach(q => { masteryBefore.value[q.knowledgeId] = store.kp(q.knowledgeId)?.mastery || 0 })
  stage.value = 'quiz'
  if (timer) clearInterval(timer)
  timer = window.setInterval(() => { elapsed.value = Math.floor((Date.now() - startAt.value) / 1000) }, 1000)
}

function choose(label: string) {
  if (submitted.value || !current.value) return
  answers.value[current.value.id] = label
}
function setText(v: string) {
  if (!current.value) return
  answers.value[current.value.id] = v
}

function submit() {
  if (!current.value || submitted.value) return
  const ans = currentAnswer.value
  if (!ans.trim()) { ElMessage.warning('先写下你的答案，再提交'); return }
  const spend = Math.max(5, Math.floor((Date.now() - startAt.value) / 1000 / Math.max(1, index.value + 1)))
  const res = store.submitAnswer(current.value, ans, 'practice', spend)
  lastAttempt.value = res.attempt
  results.value.push({ attempt: res.attempt, question: current.value })
  submitted.value = true
  if (retestMode.value) {
    if (res.attempt.isCorrect) {
      const d = diagnosePrerequisites(current.value.knowledgeId, store.db.kps, store.db.edges, store.db.attempts)
      diagnosedRootId.value = d?.root?.kp.id || current.value.knowledgeId
      ElMessage.success('诊断闭环完成：根因补课 → 原题通过')
    }
    retestMode.value = false
  }
  // 自适应排序剩余题目
  const target = Math.min(0.92, Math.max(0.2, current.value.difficulty + (res.attempt.isCorrect ? 0.14 : -0.14)))
  const rest = questions.value.slice(index.value + 1)
  rest.sort((a, b) => Math.abs(a.difficulty - target) - Math.abs(b.difficulty - target))
  questions.value = [...questions.value.slice(0, index.value + 1), ...rest]
}

function next() {
  if (index.value >= questions.value.length - 1) {
    finish()
    return
  }
  index.value += 1
  submitted.value = false
  lastAttempt.value = null
  diagnosedRootId.value = ''
  retestMode.value = false
}

function finish() {
  if (timer) clearInterval(timer)
  stage.value = 'result'
  nextTick(() => setTimeout(() => resultChart.render(), 60))
}

function retry() {
  stage.value = 'setup'
  results.value = []
  diagnosedRootId.value = ''
  retestMode.value = false
  diagnosisOpen.value = false
}

function retryWeak() {
  selectedKp.value = store.weakKps[0]?.id || selectedKp.value
  nextTick(start)
}

function addWrongCards() {
  wrongResults.value.forEach(r => store.addCardFromKp(r.question.knowledgeId))
  ElMessage.success(`已将 ${wrongResults.value.length} 个错题知识点加入闪卡`)
}

function jumpTutor(kpId: string) {
  router.push({ path: '/tutor', query: { kp: kpId } })
}

function openDiagnosis(kpId: string, retestable = false) {
  diagnosisKpId.value = kpId
  diagnosisRetestable.value = retestable
  diagnosisOpen.value = true
}

function retestOriginal() {
  if (!current.value) return
  const last = results.value[results.value.length - 1]
  if (last && last.question.id === current.value.id) results.value.pop()
  delete answers.value[current.value.id]
  submitted.value = false
  lastAttempt.value = null
  diagnosedRootId.value = ''
  retestMode.value = true
  ElMessage.info('已清空这道题的答案：带着刚补的前置概念，再答一次')
}

const mmss = computed(() => `${String(Math.floor(elapsed.value / 60)).padStart(2, '0')}:${String(elapsed.value % 60).padStart(2, '0')}`)

onUnmounted(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <div class="quiz-page">
    <PageHeader
      eyebrow="ADAPTIVE ASSESSMENT"
      title="智能测评"
      desc="从「得到一个分数」升级为「拿到一份诊断」：答错时沿知识图谱回溯前置依赖，定位真正缺失的概念，补课后再考一次。"
    >
      <template #actions>
        <button v-if="stage === 'quiz'" class="btn-ghost" @click="finish"><CircleCheck :size="14" /> 提前交卷</button>
        <button v-else class="btn-ghost" @click="router.push('/memory')"><Layers :size="14" /> 复习闪卡</button>
        <button v-if="stage !== 'quiz'" class="btn-primary" @click="stage === 'result' ? retry() : start()">
          <Play :size="15" /> {{ stage === 'result' ? '再来一组' : '开始测评' }}
        </button>
      </template>
    </PageHeader>

    <!-- 设置 -->
    <div v-if="stage === 'setup'" class="setup-grid">
      <div class="glass card-pad setup-main reveal d1">
        <div class="eyebrow">STEP 01 · 选择诊断目标</div>
        <h2 class="setup-title">今天想让哪一块<span class="grad-text">暴露问题</span>？</h2>
        <p class="setup-desc">命题 Agent 会根据该知识点的掌握度、布鲁姆层级与真题风格生成题目；答对升档、答错降档，并沿前置依赖追溯更早的缺口。</p>
        <div class="setup-hint"><GitBranch :size="12" /> 答错后自动触发前置诊断：告诉你真正缺的是哪一步</div>

        <div class="kp-grid">
          <div
            v-for="k in kpOptions.slice(0, 12)" :key="k.id" class="kp-chip"
            :class="{ on: selectedKp === k.id }" @click="selectedKp = k.id"
          >
            <span class="kpc-dot" :style="{ background: masteryColor(k.mastery) }" />
            <span class="kpc-name">{{ k.name }}</span>
            <span class="kpc-v mono">{{ (k.mastery * 100).toFixed(0) }}%</span>
          </div>
        </div>

        <div class="setup-row">
          <div class="setup-label">题目数量</div>
          <div class="count-group">
            <button v-for="n in [3, 5, 8]" :key="n" :class="{ on: count === n }" @click="count = n">{{ n }} 题</button>
          </div>
        </div>

        <div class="setup-summary">
          <div class="ss-item"><span class="dim">目标知识点</span><span>{{ store.kp(selectedKp)?.name }}</span></div>
          <div class="ss-item"><span class="dim">当前掌握度</span><span class="mono">{{ ((store.kp(selectedKp)?.mastery || 0) * 100).toFixed(0) }}%</span></div>
          <div class="ss-item"><span class="dim">平均难度</span><span class="mono">{{ difficultyAvg.toFixed(2) }}</span></div>
          <div class="ss-item"><span class="dim">预计用时</span><span class="mono">{{ count * 2 }} 分钟</span></div>
        </div>

        <button class="btn-primary start-btn" @click="start">
          <Play :size="16" /> 生成自适应测评
        </button>
        <div class="setup-note"><Sparkles :size="12" /> 生成后仍可提前交卷，作答记录会实时回写掌握度</div>
      </div>

      <div class="setup-side">
        <div class="glass card-pad reveal d2">
          <div class="section-head">
            <div class="sh-title">命题 Agent</div>
            <span class="chip violet"><Brain :size="11" /> 结构化输出</span>
          </div>
          <div class="agent-flow">
            <div class="af-step"><span class="af-i mono">01</span><div><b>知识点摘要 + 难度系数</b><p>锁定单一知识点，禁止跨点命题</p></div></div>
            <div class="af-line" />
            <div class="af-step"><span class="af-i mono">02</span><div><b>布鲁姆层级调控</b><p>记忆 → 理解 → 应用 → 分析</p></div></div>
            <div class="af-line" />
            <div class="af-step"><span class="af-i mono">03</span><div><b>真题风格对齐</b><p>选项等长、干扰项来自常见误解</p></div></div>
            <div class="af-line" />
            <div class="af-step"><span class="af-i mono">04</span><div><b>结构化 JSON 自检</b><p>题干 / 选项 / 答案 / 采分点</p></div></div>
          </div>
          <div class="af-types">
            <span class="chip">单选</span><span class="chip">填空</span><span class="chip">简答</span><span class="chip">多选</span><span class="chip">计算</span>
          </div>
        </div>

        <div class="glass card-pad reveal d3">
          <div class="section-head">
            <div class="sh-title">最近作答</div>
            <span class="tiny dim">{{ store.db.attempts.length }} 条记录</span>
          </div>
          <div v-for="a in recentAttempts" :key="a.id" class="ra-item">
            <div class="ra-score" :class="a.isCorrect ? 'ok' : 'bad'">{{ a.score }}</div>
            <div class="ra-main">
              <div class="ra-title">{{ a.kp?.name }}</div>
              <div class="ra-meta">{{ a.wrongReason || '答对' }} · {{ a.spendSeconds }}s</div>
            </div>
            <span class="chip" :class="a.isCorrect ? 'mint' : 'rose'">{{ a.isCorrect ? '正确' : '待复习' }}</span>
          </div>
          <div v-if="!recentAttempts.length" class="empty-hint">还没有作答记录</div>
        </div>
      </div>
    </div>

    <!-- 答题 -->
    <div v-else-if="stage === 'quiz'" class="quiz-stage">
      <div class="quiz-top glass">
        <div class="qt-progress">
          <span class="mono qt-count">{{ index + 1 }} / {{ questions.length }}</span>
          <div class="qt-dots">
            <span
              v-for="(q, i) in questions" :key="q.id" class="qt-dot"
              :class="{ done: i < index || (i === index && submitted), cur: i === index, ok: results[i]?.attempt.isCorrect, bad: results[i] && !results[i].attempt.isCorrect }"
            />
          </div>
        </div>
        <div class="qt-right">
          <span class="chip"><Clock :size="11" /> {{ mmss }}</span>
          <span class="chip cyan"><Zap :size="11" /> 自适应 {{ current ? current.difficulty.toFixed(2) : '' }}</span>
          <span class="chip violet">{{ bloomLabel[current?.bloom || 2] }}层级</span>
        </div>
      </div>

      <div v-if="current" class="glass card-pad question-card reveal">
        <div class="q-head">
          <div class="q-kp">
            <span class="q-kp-dot" :style="{ background: masteryColor(currentKp?.mastery || 0) }" />
            {{ currentKp?.name }}
            <span class="chip" style="margin-left: 6px">{{ currentKp?.chapter }}</span>
          </div>
          <div class="q-tags">
            <span class="chip">{{ questionTypeLabel(current.type) }}</span>
            <span class="chip">难度 {{ current.difficulty.toFixed(2) }}</span>
            <span class="chip">Bloom {{ current.bloom }}</span>
            <span class="chip" :class="current.source === 'real' ? 'amber' : 'cyan'">{{ current.source === 'real' ? '真题风格' : 'AI 生成' }}</span>
          </div>
        </div>

        <div class="q-stem">{{ current.stem }}</div>

        <div v-if="current.options?.length" class="options">
          <div
            v-for="opt in current.options" :key="opt.label" class="option"
            :class="{
              selected: currentAnswer === opt.label,
              correct: submitted && opt.label === current.answer,
              wrong: submitted && currentAnswer === opt.label && opt.label !== current.answer
            }"
            @click="choose(opt.label)"
          >
            <span class="opt-label">{{ opt.label }}</span>
            <span class="opt-content">{{ opt.content }}</span>
            <Check v-if="submitted && opt.label === current.answer" :size="15" class="opt-ic ok" />
            <X v-else-if="submitted && currentAnswer === opt.label" :size="15" class="opt-ic bad" />
          </div>
        </div>

        <div v-else-if="current.type === 'blank'" class="blank-wrap">
          <input
            :value="answers[current.id] || ''" :disabled="submitted" class="blank-input"
            placeholder="输入答案，例如 n^3 / 10 / O(n log n)"
            @input="onBlankInput"
          />
        </div>

        <div v-else class="short-wrap">
          <textarea
            :value="answers[current.id] || ''" :disabled="submitted" class="short-input" rows="6"
            placeholder="尽量分点作答，系统会按采分点逐条匹配…"
            @input="onShortInput"
          />
          <div class="short-hint">
            <CircleDot :size="11" /> 采分点 {{ current.scoringPoints.length }} 个 · 建议 3-5 句话
          </div>
        </div>

        <div v-if="!submitted" class="q-actions">
          <span class="tiny dim">作答会立即回写掌握度，并影响下一题难度</span>
          <button class="btn-primary" style="margin-left:auto" @click="submit">
            <CircleCheck :size="15" /> 提交答案
          </button>
        </div>

        <div v-else-if="lastAttempt" class="feedback" :class="lastAttempt.isCorrect ? 'ok' : 'bad'">
          <div class="fb-head">
            <div class="fb-score">
              <span class="mono">{{ lastAttempt.score }}</span>
              <span class="fb-unit">分</span>
            </div>
            <div class="fb-title">
              <div>{{ lastAttempt.isCorrect ? '采分点覆盖达标' : '诊断出明确缺口' }}</div>
              <div class="tiny dim">{{ lastAttempt.isCorrect ? '已自动升档下一题难度' : `错因：${lastAttempt.wrongReason}` }}</div>
            </div>
            <span class="chip" :class="lastAttempt.isCorrect ? 'mint' : 'rose'">{{ lastAttempt.isCorrect ? '正确' : '需复习' }}</span>
          </div>
          <p class="fb-comment">{{ lastAttempt.comment }}</p>

          <div v-if="!lastAttempt.isCorrect" class="diag-teaser">
            <div class="dt-orb"><GitBranch :size="16" /></div>
            <div class="dt-body">
              <div class="dt-t">先别急着下一题：这可能不是你以为的错因</div>
              <div class="dt-d">表面错在「{{ currentKp?.name }}」，但它可能只是某个前置概念断裂的结果。</div>
            </div>
            <button class="btn-primary dt-btn" @click="openDiagnosis(current.knowledgeId, true)">
              <SearchCheck :size="13" /> 追根溯源
            </button>
          </div>
          <div v-else-if="diagnosedRootId" class="fixed-banner">
            <CircleCheck :size="14" />
            <span>诊断闭环：根因「{{ store.kp(diagnosedRootId)?.name }}」已补课，原题通过</span>
          </div>

          <div v-if="current.type === 'short' && current.scoringPoints.length" class="points">
            <div class="points-title">采分点匹配</div>
            <div class="points-grid">
              <div v-for="p in current.scoringPoints" :key="p" class="point" :class="{ hit: lastAttempt.hitPoints.includes(p) }">
                <Check v-if="lastAttempt.hitPoints.includes(p)" :size="11" />
                <X v-else :size="11" />
                {{ p }}
              </div>
            </div>
          </div>

          <div class="fb-analysis">
            <div class="points-title">解析</div>
            <p>{{ current.analysis }}</p>
          </div>

          <div class="fb-actions">
            <button class="btn-ghost" @click="jumpTutor(current.knowledgeId)"><Sparkles :size="13" /> 回到私教补讲</button>
            <button class="btn-primary" @click="next">
              {{ index >= questions.length - 1 ? '查看测评报告' : '下一题' }} <ArrowRight :size="14" />
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 结果 -->
    <div v-else class="result-stage">
      <div class="result-hero glass reveal d1">
        <div class="rh-left">
          <div class="eyebrow">ASSESSMENT REPORT</div>
          <h2 class="rh-title">
            {{ totalScore >= 80 ? '这组题，掌握得很稳' : totalScore >= 60 ? '基础在，但缺口清晰' : '别刷题了，先补概念' }}
          </h2>
          <p class="rh-desc">{{ summaryText }}</p>
          <div class="rh-actions">
            <button class="btn-primary" @click="retryWeak"><Target :size="14" /> 针对最薄弱点再来一组</button>
            <button class="btn-ghost" @click="addWrongCards"><Plus :size="14" /> 错题加入闪卡</button>
            <button class="btn-ghost" @click="router.push('/review')"><BarChart3 :size="14" /> 查看完整复盘</button>
          </div>
        </div>
        <div class="rh-score">
          <div class="score-ring">
            <svg width="160" height="160">
              <circle cx="80" cy="80" r="66" fill="none" stroke="rgba(255,255,255,0.07)" stroke-width="8" />
              <circle
                cx="80" cy="80" r="66" fill="none" stroke="url(#sg)" stroke-width="8" stroke-linecap="round"
                :stroke-dasharray="2 * Math.PI * 66"
                :stroke-dashoffset="2 * Math.PI * 66 * (1 - totalScore / 100)"
                transform="rotate(-90 80 80)"
              />
              <defs>
                <linearGradient id="sg" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stop-color="#22d3ee" /><stop offset="1" stop-color="#a855f7" />
                </linearGradient>
              </defs>
            </svg>
            <div class="score-center">
              <div class="score-num mono">{{ totalScore }}</div>
              <div class="tiny dim">综合得分</div>
            </div>
          </div>
          <div class="rh-stats">
            <div><span class="mono">{{ correctCount }}/{{ results.length }}</span><span>正确</span></div>
            <div><span class="mono">{{ mmss }}</span><span>用时</span></div>
            <div><span class="mono">{{ wrongResults.length }}</span><span>待复习</span></div>
          </div>
        </div>
      </div>

      <div class="result-grid">
        <div class="glass card-pad reveal d2">
          <div class="section-head">
            <div class="sh-title">知识点级得分分布</div>
            <span class="chip cyan"><BarChart3 :size="11" /> 诊断视图</span>
          </div>
          <div ref="resultEl" class="result-chart" />
        </div>

        <div class="glass card-pad reveal d3">
          <div class="section-head">
            <div class="sh-title">掌握度变化</div>
            <span class="chip mint"><TrendingUp :size="11" /> 实时回写</span>
          </div>
          <div class="mastery-delta">
            <div v-for="(v, kpId) in masteryBefore" :key="kpId" class="md-item">
              <div class="md-top">
                <span>{{ store.kp(kpId)?.name }}</span>
                <span class="mono">{{ (v * 100).toFixed(0) }}% → {{ ((store.kp(kpId)?.mastery || 0) * 100).toFixed(0) }}%</span>
              </div>
              <div class="bar">
                <i :style="{ width: `${(store.kp(kpId)?.mastery || 0) * 100}%`, background: masteryColor(store.kp(kpId)?.mastery || 0) }" />
              </div>
            </div>
          </div>
        </div>

        <div v-if="wrongResults.length" class="glass card-pad wrong-card reveal d3">
          <div class="section-head">
            <div class="sh-title">错题诊断</div>
            <span class="chip rose">{{ wrongResults.length }} 题</span>
            <div class="sh-right tiny dim">已自动进入复习队列</div>
          </div>
          <div v-for="r in wrongResults" :key="r.attempt.id" class="wrong-item">
            <div class="wi-side">
              <span class="wi-score mono">{{ r.attempt.score }}</span>
              <span class="chip rose">{{ r.attempt.wrongReason }}</span>
            </div>
            <div class="wi-main">
              <div class="wi-stem">{{ r.question.stem.slice(0, 90) }}{{ r.question.stem.length > 90 ? '…' : '' }}</div>
              <div class="wi-meta">
                <span>{{ store.kp(r.question.knowledgeId)?.name }}</span>
                <span class="dot">·</span>
                <span>正确答案：{{ r.question.answer }}</span>
                <span class="dot">·</span>
                <span>你的答案：{{ r.attempt.userAnswer || '未作答' }}</span>
              </div>
              <div v-if="rootCache[r.question.knowledgeId]" class="wi-root">
                <GitBranch :size="10" />
                根因：{{ rootCache[r.question.knowledgeId]?.name }} ·
                {{ ((rootCache[r.question.knowledgeId]?.mastery || 0) * 100).toFixed(0) }}%
                <button class="wi-root-btn" @click="openDiagnosis(r.question.knowledgeId, false)">追溯</button>
              </div>
              <div v-if="r.attempt.missingPoints.length" class="wi-missing">
                <span class="tiny dim">缺失采分点</span>
                <span v-for="m in r.attempt.missingPoints" :key="m" class="missing-tag">{{ m }}</span>
              </div>
            </div>
            <button class="btn-ghost" style="height: 30px" @click="jumpTutor(r.question.knowledgeId)">
              补讲 <ChevronRight :size="12" />
            </button>
          </div>
        </div>

        <div class="glass card-pad reveal d4">
          <div class="section-head">
            <div class="sh-title">下一步调度</div>
            <span class="chip violet"><Sparkles :size="11" /> AI 建议</span>
          </div>
          <div class="next-steps">
            <div class="ns-item">
              <span class="ns-n mono">01</span>
              <div><b>回到私教补讲</b><p>{{ wrongResults[0] ? `「${store.kp(wrongResults[0].question.knowledgeId)?.name}」` : '最薄弱知识点' }}用冲刺档位重讲一遍，重点看边界条件。</p></div>
            </div>
            <div class="ns-item">
              <span class="ns-n mono">02</span>
              <div><b>完成到期闪卡</b><p>错题已自动转卡，今日 {{ store.dueCount }} 张到期，优先清理。</p></div>
            </div>
            <div class="ns-item">
              <span class="ns-n mono">03</span>
              <div><b>明日重测</b><p>掌握度回升到 0.5 以上后，再做一组同知识点升档题。</p></div>
            </div>
          </div>
          <button class="btn-primary" style="width:100%; justify-content:center; margin-top: 12px" @click="router.push('/memory')">
            <Layers :size="14" /> 去完成今日复习
          </button>
        </div>
      </div>
    </div>

    <PrereqDiagnosis
      v-model="diagnosisOpen"
      :target-kp-id="diagnosisKpId"
      :retestable="diagnosisRetestable"
      @retest="retestOriginal"
    />
  </div>
</template>

<style scoped>
.setup-grid { display: grid; grid-template-columns: 1fr 340px; gap: 16px; }
@media (max-width: 1060px) { .setup-grid { grid-template-columns: 1fr; } }
.setup-main { padding: 26px 28px; }
.setup-title { font-size: 25px; letter-spacing: -0.02em; margin: 12px 0 0; }
.setup-desc { font-size: 12.5px; color: var(--text-2); line-height: 1.8; margin: 10px 0 0; max-width: 620px; }
.setup-hint {
  display: inline-flex; align-items: center; gap: 6px; margin-top: 12px; padding: 6px 11px;
  border-radius: 20px; border: 1px solid rgba(251, 113, 133, 0.25);
  background: rgba(251, 113, 133, 0.06); color: #ffb8c4; font-size: 10px;
}
.setup-hint svg { color: var(--rose); }
.kp-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; margin-top: 22px; }
@media (max-width: 760px) { .kp-grid { grid-template-columns: repeat(2, 1fr); } }
.kp-chip {
  display: flex; align-items: center; gap: 7px; padding: 9px 10px; border-radius: 10px;
  border: 1px solid var(--line); background: rgba(255,255,255,0.02); cursor: pointer; transition: 0.2s;
}
.kp-chip:hover { border-color: var(--line-strong); }
.kp-chip.on { border-color: rgba(34,211,238,0.45); background: rgba(34,211,238,0.09); box-shadow: 0 0 18px rgba(34,211,238,0.08); }
.kpc-dot { width: 6px; height: 6px; border-radius: 50%; flex: 0 0 auto; }
.kpc-name { font-size: 11px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpc-v { margin-left: auto; font-size: 9px; color: var(--text-3); }
.setup-row { display: flex; align-items: center; gap: 16px; margin-top: 22px; }
.setup-label { font-size: 11.5px; color: var(--text-2); }
.count-group { display: flex; gap: 5px; }
.count-group button {
  height: 30px; padding: 0 14px; border-radius: 8px; border: 1px solid var(--line);
  background: rgba(255,255,255,0.02); color: var(--text-3); font-size: 11px; cursor: pointer;
}
.count-group button.on { color: #9beaf7; border-color: rgba(34,211,238,0.4); background: rgba(34,211,238,0.1); }
.setup-summary {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 22px;
  padding: 14px; border-radius: 12px; border: 1px solid var(--line); background: rgba(255,255,255,0.02);
}
.ss-item { display: flex; flex-direction: column; gap: 5px; font-size: 11.5px; color: var(--text); }
.ss-item .dim { font-size: 9.5px; }
.start-btn { width: 100%; justify-content: center; height: 44px; margin-top: 22px; font-size: 13.5px; }
.setup-note { display: flex; align-items: center; justify-content: center; gap: 6px; font-size: 9.5px; color: var(--text-3); margin-top: 11px; }
.setup-side { display: flex; flex-direction: column; gap: 16px; }
.agent-flow { margin-top: 6px; }
.af-step { display: flex; gap: 10px; }
.af-i { width: 24px; height: 24px; border-radius: 7px; display: grid; place-items: center; font-size: 9px; color: var(--cyan); background: rgba(34,211,238,0.1); border: 1px solid rgba(34,211,238,0.22); flex: 0 0 auto; }
.af-step b { font-size: 11px; color: var(--text); font-weight: 550; }
.af-step p { font-size: 9.5px; color: var(--text-3); margin: 3px 0 0; }
.af-line { width: 1px; height: 14px; background: var(--line); margin-left: 12px; }
.af-types { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); }
.af-types .chip { font-size: 9px; padding: 2px 8px; }
.ra-item { display: flex; align-items: center; gap: 9px; padding: 8px 2px; border-bottom: 1px dashed rgba(255,255,255,0.05); }
.ra-item:last-child { border-bottom: none; }
.ra-score { width: 32px; height: 32px; border-radius: 9px; display: grid; place-items: center; font-family: var(--font-mono); font-size: 12px; flex: 0 0 auto; }
.ra-score.ok { color: var(--mint); background: rgba(45,212,191,0.1); }
.ra-score.bad { color: var(--rose); background: rgba(251,113,133,0.1); }
.ra-title { font-size: 11px; color: var(--text-2); }
.ra-meta { font-size: 9px; color: var(--text-3); margin-top: 2px; }
.ra-item .chip { margin-left: auto; font-size: 8.5px; }

.quiz-stage { display: flex; flex-direction: column; gap: 14px; }
.quiz-top { display: flex; align-items: center; gap: 16px; padding: 12px 18px; }
.qt-progress { display: flex; align-items: center; gap: 12px; flex: 1; }
.qt-count { font-size: 12px; color: var(--text-2); }
.qt-dots { display: flex; gap: 5px; flex: 1; }
.qt-dot { flex: 1; height: 3px; border-radius: 3px; background: rgba(255,255,255,0.07); }
.qt-dot.done { background: rgba(34,211,238,0.28); }
.qt-dot.cur { background: var(--cyan); box-shadow: 0 0 8px rgba(34,211,238,0.6); }
.qt-dot.ok { background: var(--mint); }
.qt-dot.bad { background: var(--rose); }
.qt-right { display: flex; gap: 6px; }
.question-card { padding: 26px 30px; }
.q-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.q-kp { display: flex; align-items: center; gap: 7px; font-size: 11.5px; color: var(--text-2); }
.q-kp-dot { width: 7px; height: 7px; border-radius: 50%; }
.q-tags { display: flex; gap: 5px; margin-left: auto; flex-wrap: wrap; }
.q-tags .chip { font-size: 9px; padding: 2px 8px; }
.q-stem { font-size: 15px; line-height: 1.8; color: #eaf4ff; margin: 20px 0 22px; white-space: pre-wrap; }
.options { display: flex; flex-direction: column; gap: 9px; }
.option {
  display: flex; align-items: flex-start; gap: 11px; padding: 12px 14px; border-radius: 12px;
  border: 1px solid var(--line); background: rgba(255,255,255,0.02); cursor: pointer; transition: 0.18s;
}
.option:hover { border-color: var(--line-strong); }
.option.selected { border-color: rgba(34,211,238,0.45); background: rgba(34,211,238,0.08); }
.option.correct { border-color: rgba(45,212,191,0.5); background: rgba(45,212,191,0.08); }
.option.wrong { border-color: rgba(251,113,133,0.5); background: rgba(251,113,133,0.07); }
.opt-label {
  width: 24px; height: 24px; border-radius: 7px; display: grid; place-items: center;
  font-size: 11px; font-family: var(--font-mono); border: 1px solid var(--line); color: var(--text-3); flex: 0 0 auto;
}
.option.selected .opt-label { color: #04121a; background: var(--grad); border-color: transparent; }
.option.correct .opt-label { color: #04121a; background: var(--mint); border-color: transparent; }
.option.wrong .opt-label { color: #fff; background: var(--rose); border-color: transparent; }
.opt-content { font-size: 12.5px; color: var(--text-2); line-height: 1.65; padding-top: 2px; }
.opt-ic { margin-left: auto; flex: 0 0 auto; margin-top: 4px; }
.opt-ic.ok { color: var(--mint); } .opt-ic.bad { color: var(--rose); }
.blank-wrap { max-width: 380px; }
.blank-input {
  width: 100%; height: 44px; border-radius: 11px; border: 1px solid var(--line);
  background: rgba(10,18,32,0.65); color: var(--text); padding: 0 13px; font-size: 13px; outline: none;
}
.blank-input:focus { border-color: rgba(34,211,238,0.5); }
.short-wrap { position: relative; }
.short-input {
  width: 100%; border-radius: 12px; border: 1px solid var(--line); background: rgba(10,18,32,0.65);
  color: var(--text); padding: 13px; font-size: 12.5px; line-height: 1.8; outline: none; resize: vertical;
  font-family: var(--font-sans);
}
.short-input:focus { border-color: rgba(34,211,238,0.5); }
.short-hint { display: flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--text-3); margin-top: 7px; }
.q-actions { display: flex; align-items: center; gap: 12px; margin-top: 22px; }
.q-actions .btn-primary { height: 38px; }
.feedback { margin-top: 22px; padding: 18px; border-radius: 14px; border: 1px solid; }
.feedback.ok { border-color: rgba(45,212,191,0.3); background: rgba(45,212,191,0.05); }
.feedback.bad { border-color: rgba(251,113,133,0.28); background: rgba(251,113,133,0.04); }
.fb-head { display: flex; align-items: center; gap: 13px; }
.fb-score { display: flex; align-items: baseline; gap: 2px; }
.fb-score .mono { font-size: 32px; color: #eaf6ff; }
.fb-unit { font-size: 11px; color: var(--text-3); }
.fb-title { font-size: 13px; color: var(--text); }
.fb-title .tiny { margin-top: 3px; }
.fb-head .chip { margin-left: auto; }
.fb-comment { font-size: 12px; color: var(--text-2); line-height: 1.75; margin: 12px 0 0; }
.diag-teaser {
  display: flex; align-items: center; gap: 12px; margin-top: 14px; padding: 12px 14px;
  border-radius: 12px; border: 1px solid rgba(139, 92, 246, 0.3);
  background: linear-gradient(110deg, rgba(139, 92, 246, 0.1), rgba(34, 211, 238, 0.05));
}
.dt-orb {
  width: 36px; height: 36px; border-radius: 10px; flex: 0 0 auto; display: grid; place-items: center;
  color: #c4b5fd; background: rgba(139, 92, 246, 0.14); border: 1px solid rgba(139, 92, 246, 0.3);
}
.dt-body { flex: 1; min-width: 0; }
.dt-t { font-size: 12px; color: #eaf4ff; font-weight: 550; }
.dt-d { font-size: 10px; color: var(--text-3); margin-top: 3px; line-height: 1.6; }
.dt-btn { height: 32px; font-size: 11px; flex: 0 0 auto; }
.fixed-banner {
  display: flex; align-items: center; gap: 7px; margin-top: 14px; padding: 10px 12px; border-radius: 10px;
  font-size: 11px; color: #9df3e7; border: 1px solid rgba(45, 212, 191, 0.3); background: rgba(45, 212, 191, 0.08);
}
.fixed-banner svg { flex: 0 0 auto; }
@media (max-width: 760px) {
  .diag-teaser { flex-wrap: wrap; }
  .dt-btn { width: 100%; justify-content: center; }
}
.points { margin-top: 14px; }
.points-title { font-size: 10px; letter-spacing: 0.1em; color: var(--text-3); text-transform: uppercase; margin-bottom: 7px; }
.points-grid { display: flex; flex-wrap: wrap; gap: 6px; }
.point { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 7px; font-size: 10px; color: #ffb8c4; background: rgba(251,113,133,0.08); border: 1px solid rgba(251,113,133,0.2); }
.point.hit { color: #9df3e7; background: rgba(45,212,191,0.08); border-color: rgba(45,212,191,0.25); }
.fb-analysis { margin-top: 14px; font-size: 11.5px; color: var(--text-2); line-height: 1.8; }
.fb-analysis p { margin: 0; }
.fb-actions { display: flex; gap: 8px; margin-top: 16px; }
.fb-actions .btn-primary { margin-left: auto; }

.result-hero { display: flex; align-items: center; gap: 30px; padding: 30px; }
@media (max-width: 900px) { .result-hero { flex-direction: column; align-items: flex-start; } }
.rh-left { flex: 1; }
.rh-title { font-size: 26px; letter-spacing: -0.02em; margin: 12px 0 0; }
.rh-desc { font-size: 12.5px; color: var(--text-2); line-height: 1.8; margin: 11px 0 0; max-width: 560px; }
.rh-actions { display: flex; gap: 8px; margin-top: 20px; flex-wrap: wrap; }
.rh-score { display: flex; flex-direction: column; align-items: center; gap: 12px; }
.score-ring { position: relative; display: grid; place-items: center; }
.score-ring svg { filter: drop-shadow(0 0 12px rgba(34,211,238,0.25)); }
.score-center { position: absolute; text-align: center; }
.score-num { font-size: 42px; font-weight: 600; letter-spacing: -0.03em; }
.rh-stats { display: flex; gap: 16px; }
.rh-stats > div { text-align: center; }
.rh-stats .mono { display: block; font-size: 14px; color: var(--text); }
.rh-stats span:last-child { font-size: 9px; color: var(--text-3); }
.result-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }
@media (max-width: 900px) { .result-grid { grid-template-columns: 1fr; } }
.result-chart { height: 230px; }
.mastery-delta { display: flex; flex-direction: column; gap: 12px; }
.md-top { display: flex; justify-content: space-between; font-size: 11px; color: var(--text-2); margin-bottom: 6px; }
.md-top .mono { font-size: 10px; color: var(--text-3); }
.md-item .bar { height: 5px; }
.wrong-card { grid-column: span 2; }
@media (max-width: 900px) { .wrong-card { grid-column: span 1; } }
.wrong-item { display: flex; align-items: center; gap: 12px; padding: 12px 0; border-bottom: 1px dashed rgba(255,255,255,0.06); }
.wrong-item:last-child { border-bottom: none; }
.wi-side { display: flex; flex-direction: column; align-items: center; gap: 5px; flex: 0 0 auto; }
.wi-score { font-size: 18px; color: var(--rose); }
.wi-side .chip { font-size: 8.5px; padding: 1px 6px; }
.wi-main { flex: 1; min-width: 0; }
.wi-stem { font-size: 11.5px; color: var(--text-2); line-height: 1.6; }
.wi-meta { display: flex; gap: 5px; font-size: 9.5px; color: var(--text-3); margin-top: 4px; flex-wrap: wrap; }
.wi-root { display: flex; align-items: center; gap: 5px; margin-top: 5px; font-size: 9px; color: #ffb8c4; flex-wrap: wrap; }
.wi-root svg { color: var(--rose); }
.wi-root-btn { border: none; background: transparent; color: var(--cyan); font-size: 9px; cursor: pointer; padding: 0; }
.wi-root-btn:hover { text-decoration: underline; }
.wi-missing { display: flex; align-items: center; gap: 5px; margin-top: 6px; flex-wrap: wrap; }
.missing-tag { font-size: 8.5px; color: #ffb8c4; padding: 1px 6px; border-radius: 5px; background: rgba(251,113,133,0.08); }
.next-steps { display: flex; flex-direction: column; gap: 12px; }
.ns-item { display: flex; gap: 10px; }
.ns-n { width: 22px; height: 22px; border-radius: 6px; display: grid; place-items: center; font-size: 9px; color: var(--cyan); background: rgba(34,211,238,0.09); flex: 0 0 auto; }
.ns-item b { font-size: 11px; color: var(--text); font-weight: 550; }
.ns-item p { font-size: 10px; color: var(--text-3); line-height: 1.65; margin: 3px 0 0; }
</style>
