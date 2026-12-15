<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  FileText, Sparkles, TrendingUp, Target, Clock, CheckCircle2, Download, Brain,
  Network, Mic, Square, DownloadCloud, Award, Lightbulb, Gauge, ArrowRight, Layers
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import { useAppStore } from '@/stores/app'
import {
  buildWeeklyNarrative, generateOnePage, buildMindmap, masteryColor, normalize, tokens
} from '@/engine/localAi'
import { renderMarkdown, downloadText, pct, dateLabel } from '@/utils/format'
import { useEChart, chartTooltip, axisLabel, axisLine, splitLine } from '@/utils/chart'

const store = useAppStore()
const router = useRouter()

const trendEl = ref<HTMLElement>()
const masteryEl = ref<HTMLElement>()
const mindmapEl = ref<HTMLElement>()

const chapterName = ref(store.chapters.find(c => c.chapter === '图')?.chapter || store.chapters[0]?.chapter || '')

const stats = computed(() => store.last14)
const weekly = computed(() => buildWeeklyNarrative(
  store.db.dailyStats,
  store.db.kps,
  [...store.db.attempts].reverse()
))
const narrativeHtml = computed(() => renderMarkdown(weekly.value.narrative))
const weekRange = computed(() => {
  const last7 = store.db.dailyStats.slice(-7)
  if (!last7.length) return ''
  return `${dateLabel(last7[0].date)} - ${dateLabel(last7[last7.length - 1].date)}`
})

const chapterKps = computed(() => store.leaves.filter(k => k.chapter === chapterName.value))
const chapterChunks = computed(() =>
  store.db.chunks.filter(c => c.kpIds.some(id => chapterKps.value.some(k => k.id === id))).length
)
const chapterMastery = computed(() =>
  chapterKps.value.length ? chapterKps.value.reduce((s, k) => s + k.mastery, 0) / chapterKps.value.length : 0
)
const noteContent = computed(() =>
  generateOnePage(chapterName.value, store.db.kps, store.db.chunks, store.db.materials)
)
const noteHtml = computed(() => renderMarkdown(noteContent.value))

function exportNote() {
  downloadText(`${chapterName.value}-一页纸笔记.md`, noteContent.value)
  ElMessage.success('一页纸已导出为 Markdown')
}

function exportWeekly() {
  const w = weekly.value
  const md = [
    '# 知序 LearnFlow · 本周学习复盘',
    '',
    `> 统计区间：${weekRange.value}`,
    '',
    `- 本周投入：${w.totalMinutes} 分钟`,
    `- 完成题目：${w.totalQuestions} 道`,
    `- 最近正确率：${w.rate}%`,
    `- 掌握度提升：${w.delta.toFixed(1)} 个百分点`,
    '',
    '## AI 复盘叙事',
    '',
    w.narrative
  ].join('\n')
  downloadText('知序-本周学习复盘.md', md)
  ElMessage.success('周报已导出')
}

/* ---------- 图表 ---------- */
useEChart(trendEl, () => {
  const data = stats.value
  const accuracy = data.map(d => d.questionCount ? Number((d.correctCount / d.questionCount * 100).toFixed(0)) : null)
  return {
    tooltip: { ...chartTooltip, trigger: 'axis' },
    grid: { left: 36, right: 42, top: 30, bottom: 24 },
    xAxis: {
      type: 'category',
      data: data.map(d => d.date.slice(5).replace('-', '/')),
      axisLabel, axisLine, axisTick: { show: false }
    },
    yAxis: [
      { type: 'value', name: '分钟', nameTextStyle: { color: '#607394', fontSize: 9 }, axisLabel, splitLine, axisLine: { show: false } },
      { type: 'value', name: '正确率', nameTextStyle: { color: '#607394', fontSize: 9 }, axisLabel: { ...axisLabel, formatter: '{value}%' }, splitLine: { show: false }, axisLine: { show: false }, min: 0, max: 100 }
    ],
    series: [
      {
        type: 'bar', name: '学习时长', data: data.map(d => d.studyMinutes), barWidth: 9,
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: 'rgba(34,211,238,0.85)' }, { offset: 1, color: 'rgba(34,211,238,0.08)' }]
          }
        }
      },
      {
        type: 'line', name: '正确率', yAxisIndex: 1, data: accuracy, smooth: true, connectNulls: true,
        symbol: 'circle', symbolSize: 4, lineStyle: { color: '#fbbf24', width: 2 }, itemStyle: { color: '#fbbf24' }
      }
    ]
  }
}, () => stats.value)

useEChart(masteryEl, () => {
  const list = [...store.chapterMastery].sort((a, b) => a.avg - b.avg)
  return {
    tooltip: { ...chartTooltip, valueFormatter: (v: any) => `${v}%` },
    grid: { left: 78, right: 40, top: 8, bottom: 8 },
    xAxis: { type: 'value', max: 100, axisLabel: { ...axisLabel, formatter: '{value}%' }, splitLine, axisLine: { show: false } },
    yAxis: {
      type: 'category', data: list.map(c => c.chapter),
      axisLabel: { color: '#9db0cf', fontSize: 10 }, axisLine, axisTick: { show: false }
    },
    series: [{
      type: 'bar', barWidth: 11,
      data: list.map(c => ({
        value: Number((c.avg * 100).toFixed(0)),
        itemStyle: { color: masteryColor(c.avg), borderRadius: [0, 6, 6, 0] }
      })),
      label: { show: true, position: 'right', formatter: '{c}%', color: '#9db0cf', fontSize: 9 }
    }]
  }
}, () => store.chapterMastery)

useEChart(mindmapEl, () => {
  const chapter = store.chapters.find(c => c.chapter === chapterName.value)
  if (!chapter) return { series: [] }
  return {
    tooltip: { ...chartTooltip },
    series: [{
      type: 'tree',
      data: [buildMindmap(chapter, store.db.kps)],
      top: 14, left: 84, bottom: 14, right: 96,
      orient: 'LR',
      symbolSize: 7,
      initialTreeDepth: 2,
      label: {
        position: 'left', align: 'right', verticalAlign: 'middle',
        color: '#c8d6ec', fontSize: 10, formatter: '{b}'
      },
      leaves: { label: { position: 'right', align: 'left', color: '#9db0cf', fontSize: 10 } },
      lineStyle: { color: 'rgba(34,211,238,0.26)', width: 1.1, curveness: 0.5 },
      itemStyle: { borderColor: 'rgba(255,255,255,0.45)' },
      emphasis: { focus: 'descendant' },
      expandAndCollapse: true,
      animationDuration: 500
    }]
  }
}, () => [chapterName.value, store.db.kps])

/* ---------- 费曼口述 ---------- */
const kpOptions = computed(() => store.leaves)
const kpId = ref(store.weakKps[0]?.id || store.leaves[0]?.id || '')
const transcript = ref('')
const interim = ref('')
const recording = ref(false)
const seconds = ref(0)
const supported = ref(
  typeof window !== 'undefined' &&
  Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)
)
let rec: any = null
let timer: number | undefined

const currentKp = computed(() => store.kp(kpId.value))
const fullText = computed(() => transcript.value + interim.value)
const timerText = computed(() => {
  const m = String(Math.floor(seconds.value / 60)).padStart(2, '0')
  const s = String(seconds.value % 60).padStart(2, '0')
  return `${m}:${s}`
})

const analysis = computed(() => {
  const kp = currentKp.value
  if (!kp) return { score: 0, hit: [] as string[], missed: [] as string[], total: 0 }
  const refTokens = [...new Set(tokens(`${kp.name} ${kp.summary}`))].filter(t => t.length >= 2).slice(0, 16)
  const norm = normalize(fullText.value)
  const hit = refTokens.filter(t => norm.includes(normalize(t)))
  return {
    score: refTokens.length ? Math.round(hit.length / refTokens.length * 100) : 0,
    hit,
    missed: refTokens.filter(t => !hit.includes(t)).slice(0, 6),
    total: refTokens.length
  }
})

function startTimer() {
  seconds.value = 0
  timer = window.setInterval(() => { seconds.value += 1 }, 1000)
}
function stopTimer() {
  if (timer) { clearInterval(timer); timer = undefined }
}

function startRec() {
  if (recording.value) return
  transcript.value = ''
  interim.value = ''
  recording.value = true
  startTimer()
  if (!supported.value) {
    ElMessage.info('当前浏览器不支持语音识别，已切换为文字输入模式')
    return
  }
  try {
    const Ctor = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    rec = new Ctor()
    rec.lang = 'zh-CN'
    rec.continuous = true
    rec.interimResults = true
    rec.onresult = (e: any) => {
      let finalText = ''
      let interimText = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript
        if (e.results[i].isFinal) finalText += t
        else interimText += t
      }
      if (finalText) transcript.value += finalText
      interim.value = interimText
    }
    rec.onerror = () => {
      ElMessage.warning('麦克风不可用或权限被拒绝，可直接使用文字输入')
      recording.value = false
      interim.value = ''
      stopTimer()
    }
    rec.onend = () => {
      recording.value = false
      interim.value = ''
      stopTimer()
    }
    rec.start()
    ElMessage.success('开始聆听，讲完后点击停止')
  } catch {
    supported.value = false
    ElMessage.info('语音识别启动失败，已切换为文字输入模式')
  }
}

function stopRec() {
  try { rec?.stop() } catch { /* ignore */ }
  rec = null
  recording.value = false
  interim.value = ''
  stopTimer()
  if (transcript.value.trim()) {
    ElMessage.info('已停止录音，点击「评分并回写」完成这次输出')
  }
}

function scoreAndApply() {
  if (recording.value) stopRec()
  const kp = currentKp.value
  if (!kp) return
  if (!transcript.value.trim()) {
    ElMessage.warning('还没有讲解内容，先讲两句或点「示例讲解」')
    return
  }
  const score = analysis.value.score
  store.updateMastery(kpId.value, Math.max(35, score))
  ElMessage.success(`口述评分 ${score} 分 · 已回写「${kp.name}」掌握度`)
}

function fillSample() {
  const kp = currentKp.value
  if (!kp) return
  transcript.value = `${kp.name}：${kp.summary} 我在做题时会先确认它的前提条件，再分析时间复杂度，最后用一个小例子检查边界情况。`
  ElMessage.info('已填入参考讲解，可直接点击评分演示')
}

watch(kpId, () => {
  transcript.value = ''
  interim.value = ''
  seconds.value = 0
})

onUnmounted(() => {
  try { rec?.stop() } catch { /* ignore */ }
  rec = null
  stopTimer()
})
</script>

<template>
  <div class="review-page">
    <PageHeader
      eyebrow="OUTPUT & REVIEW"
      title="输出与复盘"
      desc="学习的终点不是「看过」，而是「讲得出」。复盘 Agent 把两周行为数据转成叙事、导图与一页纸，再用费曼口述检验你是否真的掌握。"
    >
      <template #actions>
        <button class="btn-ghost" @click="exportWeekly">
          <DownloadCloud :size="14" /> 导出周报
        </button>
        <button class="btn-primary" @click="router.push('/quiz')">
          <Target :size="15" /> 去测一组
        </button>
      </template>
    </PageHeader>

    <div class="kpi-row">
      <div class="glass kpi reveal d1">
        <Clock :size="18" class="ki cyan" />
        <div>
          <div class="stat-value">{{ Math.floor(weekly.totalMinutes / 60) }}<span class="unit">h</span>{{ weekly.totalMinutes % 60 }}<span class="unit">m</span></div>
          <div class="stat-label">近 7 天投入</div>
        </div>
        <span class="chip cyan">{{ weekRange }}</span>
      </div>
      <div class="glass kpi reveal d2">
        <CheckCircle2 :size="18" class="ki violet" />
        <div>
          <div class="stat-value">{{ weekly.totalQuestions }}<span class="unit">题</span></div>
          <div class="stat-label">完成练习</div>
        </div>
        <span class="chip violet">闭环</span>
      </div>
      <div class="glass kpi reveal d3">
        <Target :size="18" class="ki mint" />
        <div>
          <div class="stat-value">{{ weekly.rate }}<span class="unit">%</span></div>
          <div class="stat-label">最近 10 次正确率</div>
        </div>
        <span class="chip mint">实时</span>
      </div>
      <div class="glass kpi reveal d4">
        <TrendingUp :size="18" class="ki amber" />
        <div>
          <div class="stat-value">+{{ weekly.delta.toFixed(1) }}<span class="unit">pp</span></div>
          <div class="stat-label">掌握度提升</div>
        </div>
        <span class="chip amber">上行</span>
      </div>
    </div>

    <div class="rev-grid">
      <!-- 趋势 -->
      <div class="glass card-pad span-7 reveal d1">
        <div class="section-head">
          <div class="sh-title">近 14 天投入与正确率</div>
          <span class="chip cyan"><Gauge :size="11" /> 双轴联动</span>
          <div class="sh-right tiny dim">柱状为分钟，折线为正确率</div>
        </div>
        <div ref="trendEl" class="chart chart-trend" />
      </div>

      <!-- 章节掌握度 -->
      <div class="glass card-pad span-5 reveal d2">
        <div class="section-head">
          <div class="sh-title">章节掌握度对比</div>
          <span class="chip mint">{{ pct(store.overallMastery) }}</span>
        </div>
        <div ref="masteryEl" class="chart chart-mastery" />
        <div class="chart-foot">
          当前最薄弱：<b>{{ store.weakKps[0]?.name }}</b> · {{ ((store.weakKps[0]?.mastery || 0) * 100).toFixed(0) }}%
        </div>
      </div>

      <!-- AI 叙事 -->
      <div class="glass card-pad span-7 reveal d3">
        <div class="section-head">
          <div class="sh-title">AI 学习叙事</div>
          <span class="chip violet"><Sparkles :size="11" /> REVIEW AGENT</span>
          <div class="sh-right tiny dim">基于两周行为数据</div>
        </div>
        <div class="narrative">
          <div class="nar-orb"><Brain :size="16" /></div>
          <div class="rich nar-body" v-html="narrativeHtml" />
        </div>
        <div class="nar-foot">
          <span class="tiny dim"><Layers :size="11" /> 已对齐掌握度、到期队列、作答记录与计划偏差</span>
          <button class="btn-ghost" style="height: 28px; font-size: 10.5px" @click="exportWeekly">
            <Download :size="12" /> 保存
          </button>
        </div>
      </div>

      <!-- 思维导图 -->
      <div class="glass card-pad span-5 reveal d4">
        <div class="section-head">
          <div class="sh-title">章节思维导图</div>
          <span class="chip cyan"><Network :size="11" /> 知识结构</span>
        </div>
        <div class="chapter-tabs">
          <button
            v-for="c in store.chapters" :key="c.id" class="ct-tab"
            :class="{ on: chapterName === c.chapter }" @click="chapterName = c.chapter"
          >
            {{ c.chapter }}
          </button>
        </div>
        <div ref="mindmapEl" class="chart chart-mind" />
        <div class="chart-foot">颜色越暖代表掌握度越低，红色节点是优先攻克对象</div>
      </div>

      <!-- 一页纸 -->
      <div class="glass card-pad span-7 reveal d5">
        <div class="section-head">
          <div class="sh-title">一页纸笔记</div>
          <span class="chip cyan">{{ chapterName }} · 一页纸</span>
          <span class="chip mint"><FileText :size="11" /> {{ chapterChunks }} 条切片</span>
          <div class="sh-right">
            <span class="tiny dim">掌握度 {{ pct(chapterMastery) }}</span>
            <button class="btn-ghost" style="height: 29px; font-size: 11px" @click="exportNote">
              <Download :size="12" /> 导出
            </button>
          </div>
        </div>
        <div class="chapter-tabs">
          <button
            v-for="c in store.chapters" :key="c.id" class="ct-tab"
            :class="{ on: chapterName === c.chapter }" @click="chapterName = c.chapter"
          >
            {{ c.chapter }}
          </button>
        </div>
        <div class="onepaper">
          <div class="rich" v-html="noteHtml" />
        </div>
        <div class="chart-foot">
          <Sparkles :size="10" /> 由复盘 Agent 基于教材切片生成，并附出处页码，可追溯到 RAG 原文
        </div>
      </div>

      <!-- 费曼口述 -->
      <div class="glass card-pad span-5 reveal d6">
        <div class="section-head">
          <div class="sh-title">费曼口述</div>
          <span class="chip amber"><Mic :size="11" /> OUTPUT TEST</span>
        </div>
        <div class="fy-kp">
          <span class="tiny dim">讲解对象</span>
          <el-select v-model="kpId" size="small" class="fy-select">
            <el-option v-for="k in kpOptions" :key="k.id" :label="`${k.chapter} · ${k.name}`" :value="k.id" />
          </el-select>
        </div>

        <div class="fy-stage" :class="{ rec: recording }">
          <button class="fy-mic" :class="{ rec: recording }" @click="recording ? stopRec() : startRec()">
            <component :is="recording ? Square : Mic" :size="20" />
          </button>
          <div class="fy-stage-info">
            <div class="fy-t">{{ recording ? '正在聆听你的讲解…' : '点击麦克风开始口述' }}</div>
            <div class="tiny dim">
              {{ recording ? timerText : supported ? '语音实时转写 · 按关键词覆盖度评分' : '当前浏览器不支持语音，可直接在下方输入' }}
            </div>
          </div>
          <div v-if="recording" class="fy-wave">
            <i v-for="n in 5" :key="n" :style="{ animationDelay: `${n * 0.12}s` }" />
          </div>
        </div>

        <textarea
          v-model="transcript"
          class="fy-input"
          rows="5"
          :placeholder="`用自己的话讲清「${currentKp?.name || '这个知识点'}」：它解决什么问题、前提条件、复杂度、易错点……`"
        />
        <div v-if="interim" class="fy-interim">识别中：{{ interim }}</div>

        <div class="fy-score">
          <div class="fy-score-head">
            <span>关键词覆盖度</span>
            <span class="mono">{{ analysis.score }}%</span>
          </div>
          <div class="bar"><i :style="{ width: `${analysis.score}%` }" /></div>
          <div class="fy-tokens">
            <span v-for="t in analysis.hit.slice(0, 4)" :key="`h-${t}`" class="fyt hit">{{ t }}</span>
            <span v-for="t in analysis.missed.slice(0, 4)" :key="`m-${t}`" class="fyt miss">{{ t }}</span>
          </div>
        </div>

        <div class="fy-actions">
          <button class="btn-primary" @click="scoreAndApply"><Award :size="13" /> 评分并回写</button>
          <button class="btn-ghost" @click="fillSample"><Lightbulb :size="13" /> 示例讲解</button>
        </div>
        <div class="fy-note">
          <ArrowRight :size="11" /> 口述评分会回写掌握度，并同步给规划 Agent 调整明日任务
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 980px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 12px; padding: 14px 17px; }
.ki { color: var(--cyan); flex: 0 0 auto; }
.ki.mint { color: var(--mint); } .ki.violet { color: #c4b5fd; } .ki.amber { color: var(--amber); }
.kpi .stat-value { font-size: 22px; }
.kpi .unit { font-size: 10px; color: var(--text-3); margin-left: 2px; font-family: var(--font-sans); }
.kpi .chip { margin-left: auto; font-size: 9px; white-space: nowrap; }

.rev-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 16px; margin-top: 16px; }
.span-5 { grid-column: span 5; }
.span-7 { grid-column: span 7; }
@media (max-width: 1080px) { .span-5, .span-7 { grid-column: span 12; } }

.chart { width: 100%; }
.chart-trend { height: 226px; }
.chart-mastery { height: 226px; }
.chart-mind { height: 268px; }
.chart-foot { display: flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--text-3); margin-top: 9px; line-height: 1.6; }
.chart-foot b { color: #ffb8c4; font-weight: 600; }
.chart-foot svg { color: var(--cyan); }

.narrative { display: flex; gap: 12px; }
.nar-orb { width: 34px; height: 34px; flex: 0 0 auto; border-radius: 11px; display: grid; place-items: center; color: #c4b5fd; background: rgba(139, 92, 246, 0.13); border: 1px solid rgba(139, 92, 246, 0.3); }
.nar-body { flex: 1; font-size: 12.5px; line-height: 1.9; }
.nar-body :deep(p) { margin-bottom: 8px; }
.nar-foot { display: flex; align-items: center; gap: 8px; margin-top: 12px; padding-top: 11px; border-top: 1px dashed var(--line); }
.nar-foot span { display: inline-flex; align-items: center; gap: 5px; }
.nar-foot button { margin-left: auto; }

.chapter-tabs { display: flex; gap: 5px; flex-wrap: wrap; margin-bottom: 8px; }
.ct-tab {
  height: 25px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.025); color: var(--text-3); font-size: 10.5px; cursor: pointer; transition: 0.2s;
}
.ct-tab:hover { color: var(--text-2); border-color: var(--line-strong); }
.ct-tab.on {
  color: #d6fbff; border-color: rgba(34, 211, 238, 0.42);
  background: rgba(34, 211, 238, 0.12); box-shadow: 0 0 14px rgba(34, 211, 238, 0.1);
}

.onepaper {
  max-height: 318px; overflow-y: auto; padding: 14px 16px; border-radius: 13px;
  border: 1px solid var(--line); background: rgba(8, 15, 28, 0.5);
}
.onepaper .rich :deep(h1) { font-size: 16px; margin: 0 0 8px; }
.onepaper .rich :deep(h2) { font-size: 13px; margin: 14px 0 7px; color: #9beaf7; }
.onepaper .rich :deep(blockquote) { font-size: 11px; }

.fy-kp { display: flex; align-items: center; gap: 9px; margin-bottom: 12px; }
.fy-select { flex: 1; }
.fy-stage {
  display: flex; align-items: center; gap: 13px; padding: 13px 14px; border-radius: 14px;
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025); transition: 0.3s;
}
.fy-stage.rec { border-color: rgba(251, 113, 133, 0.35); background: rgba(251, 113, 133, 0.06); }
.fy-mic {
  width: 46px; height: 46px; border-radius: 50%; flex: 0 0 auto; display: grid; place-items: center;
  border: 1px solid rgba(34, 211, 238, 0.35); background: rgba(34, 211, 238, 0.1); color: var(--cyan);
  cursor: pointer; transition: 0.25s;
}
.fy-mic:hover { transform: scale(1.06); box-shadow: 0 0 22px rgba(34, 211, 238, 0.25); }
.fy-mic.rec { border-color: rgba(251, 113, 133, 0.5); background: rgba(251, 113, 133, 0.16); color: #ffb8c4; box-shadow: 0 0 24px rgba(251, 113, 133, 0.3); }
.fy-stage-info { flex: 1; min-width: 0; }
.fy-t { font-size: 12px; color: var(--text); }
.fy-wave { display: flex; align-items: center; gap: 3px; height: 24px; }
.fy-wave i { width: 3px; height: 8px; border-radius: 2px; background: var(--rose); animation: wave 0.9s ease-in-out infinite alternate; }
@keyframes wave { from { height: 5px; opacity: 0.5; } to { height: 22px; opacity: 1; } }

.fy-input {
  width: 100%; margin-top: 11px; padding: 11px 13px; border-radius: 12px; resize: vertical;
  border: 1px solid var(--line); background: rgba(10, 18, 32, 0.65); color: var(--text);
  font-family: var(--font-sans); font-size: 12px; line-height: 1.75; outline: none;
}
.fy-input:focus { border-color: rgba(34, 211, 238, 0.45); box-shadow: 0 0 16px rgba(34, 211, 238, 0.08); }
.fy-interim { font-size: 9.5px; color: var(--text-3); margin-top: 5px; }

.fy-score { margin-top: 12px; }
.fy-score-head { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--text-2); margin-bottom: 6px; }
.fy-tokens { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; min-height: 20px; }
.fyt { font-size: 9px; padding: 2px 7px; border-radius: 20px; border: 1px solid var(--line); }
.fyt.hit { color: #9df3e7; border-color: rgba(45, 212, 191, 0.3); background: rgba(45, 212, 191, 0.1); }
.fyt.miss { color: var(--text-3); border-color: var(--line); background: rgba(255, 255, 255, 0.02); text-decoration: line-through; }
.fy-actions { display: flex; gap: 8px; margin-top: 13px; }
.fy-actions .btn-primary { height: 34px; font-size: 12px; }
.fy-actions .btn-ghost { height: 34px; font-size: 12px; }
.fy-note { display: flex; align-items: center; gap: 5px; font-size: 9px; color: var(--text-3); margin-top: 11px; }
.fy-note svg { color: var(--cyan); }
</style>
