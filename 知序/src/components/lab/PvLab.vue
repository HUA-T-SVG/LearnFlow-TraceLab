<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import {
  Workflow, Play, Pause, RotateCcw, TriangleAlert, CircleCheck,
  ChevronRight, ArrowRight, LockKeyhole
} from 'lucide-vue-next'
import { createPvRuntime, pvScenarios, stepPv, type PvRuntime, type PvState } from '@/engine/labPv'

const PROC_COLORS = ['#22d3ee', '#8b5cf6', '#2dd4bf', '#fbbf24', '#fb7185']

const scenarioId = ref('pc')
const scenario = computed(() => pvScenarios.find(s => s.id === scenarioId.value) || pvScenarios[0])
const runtime = ref<PvRuntime>(createPvRuntime(scenario.value))
const auto = ref(false)
let timer: number | undefined

const states: PvState[] = ['就绪', '运行', '阻塞', '结束']
const stateClass: Record<PvState, string> = { 就绪: 'ready', 运行: 'run', 阻塞: 'blocked', 结束: 'done' }

const groups = computed(() => {
  const map: Record<PvState, Array<{ id: string; name: string; color: string }>> = { 就绪: [], 运行: [], 阻塞: [], 结束: [] }
  scenario.value.procs.forEach((p, i) => {
    map[runtime.value.states[p.id]].push({ ...p, color: PROC_COLORS[i % PROC_COLORS.length] })
  })
  return map
})

const currentOp = computed(() => scenario.value.ops[runtime.value.index])
const progress = computed(() => runtime.value.index / Math.max(1, scenario.value.ops.length))
const ended = computed(() => runtime.value.index >= scenario.value.ops.length)
const chainText = computed(() => {
  if (!runtime.value.deadlock || !runtime.value.chain.length) return ''
  return [...runtime.value.chain, runtime.value.chain[0]].join(' → ')
})

function colorOf(pid: string) {
  const idx = scenario.value.procs.findIndex(p => p.id === pid)
  return PROC_COLORS[Math.max(0, idx) % PROC_COLORS.length]
}

function stopAuto() {
  auto.value = false
  if (timer) {
    clearInterval(timer)
    timer = undefined
  }
}

function toggleAuto() {
  if (auto.value) {
    stopAuto()
    return
  }
  if (runtime.value.deadlock || ended.value) reset()
  auto.value = true
  timer = window.setInterval(() => {
    const log = stepPv(runtime.value, scenario.value)
    if (!log || runtime.value.deadlock || runtime.value.index >= scenario.value.ops.length) stopAuto()
  }, 1050)
}

function step() {
  if (auto.value) stopAuto()
  stepPv(runtime.value, scenario.value)
}

function reset() {
  stopAuto()
  runtime.value = createPvRuntime(scenario.value)
}

function selectScenario(id: string) {
  scenarioId.value = id
  reset()
}

onUnmounted(stopAuto)

function buildReport() {
  const rt = runtime.value
  return [
    '# 408 仿真实验报告 · PV 操作与进程状态机',
    '',
    `- 场景：${scenario.value.name}`,
    `- 进度：${rt.index} / ${scenario.value.ops.length} 步`,
    `- 信号量：${Object.entries(rt.sems).map(([k, v]) => `${k}=${v.value}`).join('，')}`,
    `- 进程状态：${scenario.value.procs.map(p => `${p.name}=${rt.states[p.id]}`).join('，')}`,
    `- 死锁：${rt.deadlock ? `检测到，循环等待 ${chainText.value}` : '未检测到'}`,
    '',
    '## 事件日志',
    '',
    ...[...rt.logs].reverse().map(l => `${l.step}. ${l.text}`),
    '',
    '## 实验结论',
    '',
    rt.deadlock
      ? '所有进程都进入阻塞态并相互等待对方持有的资源，形成循环等待。解决方案：资源有序分配、最多允许 4 位哲学家同时拿叉、或一次性拿起两只叉。'
      : scenario.value.hint
  ].join('\n')
}

defineExpose({ reset, buildReport })
</script>

<template>
  <div class="lab-grid pv-grid">
    <div class="glass card-pad lab-control">
      <div class="section-head">
        <div class="sh-title">PV 实验台</div>
        <span class="chip cyan"><Workflow :size="11" /> SEMAPHORE</span>
      </div>

      <div class="lab-param">
        <div class="lab-param-head"><span>实验场景</span><b class="mono">{{ scenario.name }}</b></div>
        <div class="lab-seg wrap">
          <button
            v-for="s in pvScenarios" :key="s.id" class="lab-seg-btn" :class="{ on: scenarioId === s.id }"
            @click="selectScenario(s.id)"
          >{{ s.name }}</button>
        </div>
      </div>

      <p class="pv-desc">{{ scenario.desc }}</p>

      <div class="pv-progress">
        <div class="bar"><i :style="{ width: `${progress * 100}%` }" /></div>
        <div class="pv-progress-meta">
          <span class="mono">{{ runtime.index }} / {{ scenario.ops.length }} 步</span>
          <span v-if="currentOp" class="pv-next">下一步：{{ currentOp.pid }} · {{ currentOp.kind }}{{ currentOp.sem ? `(${currentOp.sem})` : '' }}</span>
        </div>
      </div>

      <div class="pv-actions">
        <button class="btn-primary pv-btn" :disabled="ended || runtime.deadlock" @click="step">
          <ChevronRight :size="14" /> 单步执行
        </button>
        <button class="btn-ghost pv-btn" :disabled="ended && !auto" @click="toggleAuto">
          <Pause v-if="auto" :size="13" />
          <Play v-else :size="13" />
          {{ auto ? '暂停' : '自动播放' }}
        </button>
        <button class="btn-ghost pv-btn" @click="reset"><RotateCcw :size="13" /> 重置</button>
      </div>

      <div class="lab-strip-label">事件日志</div>
      <div class="pv-log">
        <div v-for="l in runtime.logs" :key="l.step" class="log-item" :class="l.type">
          <span class="log-step mono">{{ l.step }}</span>
          <span class="log-text">{{ l.text }}</span>
        </div>
        <div v-if="!runtime.logs.length" class="pv-empty">点击「单步执行」或「自动播放」开始观察。</div>
      </div>
    </div>

    <div class="lab-viz-col">
      <div class="glass card-pad">
        <div class="section-head">
          <div class="sh-title">进程状态机</div>
          <span class="chip violet"><Workflow :size="11" /> STATE MACHINE</span>
        </div>

        <div class="state-flow">
          <div class="state-node ready">
            <div class="sn-head"><span>就绪</span><b>{{ groups['就绪'].length }}</b></div>
            <div class="sn-chips">
              <span v-for="p in groups['就绪']" :key="p.id" class="proc-chip" :style="{ borderColor: p.color, color: p.color }">{{ p.id }}</span>
              <span v-if="!groups['就绪'].length" class="sn-none">—</span>
            </div>
          </div>
          <div class="state-arrow"><span>调度</span><ArrowRight :size="12" /></div>
          <div class="state-node run">
            <div class="sn-head"><span>运行</span><b>{{ groups['运行'].length }}</b></div>
            <div class="sn-chips">
              <span v-for="p in groups['运行']" :key="p.id" class="proc-chip" :style="{ borderColor: p.color, color: p.color }">{{ p.id }}</span>
              <span v-if="!groups['运行'].length" class="sn-none">—</span>
            </div>
          </div>
          <div class="state-arrow"><span>完成</span><ArrowRight :size="12" /></div>
          <div class="state-node done">
            <div class="sn-head"><span>结束</span><b>{{ groups['结束'].length }}</b></div>
            <div class="sn-chips">
              <span v-for="p in groups['结束']" :key="p.id" class="proc-chip" :style="{ borderColor: p.color, color: p.color }">{{ p.id }}</span>
              <span v-if="!groups['结束'].length" class="sn-none">—</span>
            </div>
          </div>
        </div>

        <div class="state-block-row">
          <div class="state-node blocked">
            <div class="sn-head"><span>阻塞</span><b>{{ groups['阻塞'].length }}</b></div>
            <div class="sn-chips">
              <span v-for="p in groups['阻塞']" :key="p.id" class="proc-chip" :style="{ borderColor: p.color, color: p.color }">{{ p.id }}</span>
              <span v-if="!groups['阻塞'].length" class="sn-none">—</span>
            </div>
          </div>
          <div class="state-legend">
            <div><span class="lg-dot run" /> 运行 → 阻塞：P 操作失败</div>
            <div><span class="lg-dot ready" /> 阻塞 → 就绪：V 操作唤醒</div>
            <div><span class="lg-dot done" /> 运行 → 结束：进程完成</div>
          </div>
        </div>

        <div v-if="runtime.deadlock" class="deadlock">
          <TriangleAlert :size="18" />
          <div>
            <div class="dl-t">检测到死锁：循环等待</div>
            <div class="dl-chain mono">{{ chainText }}</div>
            <div class="dl-fix">解决思路：资源有序分配、最多允许 4 人同时拿叉、或一次性申请两只叉。</div>
          </div>
        </div>
        <div v-else-if="ended" class="pv-success">
          <CircleCheck :size="15" /> 全部操作执行完毕，未检测到死锁。
        </div>
      </div>

      <div class="glass card-pad">
        <div class="section-head">
          <div class="sh-title">信号量状态</div>
          <span class="chip mint"><LockKeyhole :size="11" /> LIVE</span>
        </div>
        <div class="sem-grid">
          <div v-for="(s, name) in runtime.sems" :key="name" class="sem-card" :class="{ zero: s.value === 0 }">
            <div class="sem-top">
              <span class="sem-name mono">{{ name }}</span>
              <b class="sem-val">{{ s.value }}</b>
            </div>
            <div class="sem-row">持有：<b :style="{ color: s.holder ? colorOf(s.holder) : 'var(--text-3)' }">{{ s.holder || '—' }}</b></div>
            <div class="sem-row">
              等待：
              <template v-if="s.queue.length">
                <span v-for="q in s.queue" :key="q" class="sem-wait" :style="{ color: colorOf(q), borderColor: colorOf(q) }">{{ q }}</span>
              </template>
              <span v-else class="dim">无</span>
            </div>
          </div>
        </div>

        <div class="lab-tip">
          <b>观察要点</b>
          <span>{{ scenario.hint }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pv-desc { font-size: 10.5px; line-height: 1.75; color: var(--text-3); margin: 12px 0 0; }
.pv-progress { margin-top: 14px; }
.pv-progress-meta { display: flex; justify-content: space-between; align-items: center; margin-top: 6px; font-size: 9px; color: var(--text-3); gap: 8px; }
.pv-next { color: #9beaf7; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pv-actions { display: flex; gap: 6px; margin-top: 12px; flex-wrap: wrap; }
.pv-btn { height: 31px; font-size: 10.5px; padding: 0 10px; }
.pv-log {
  max-height: 260px; overflow-y: auto; display: flex; flex-direction: column; gap: 5px;
  padding-right: 4px;
}
.log-item {
  display: flex; gap: 7px; padding: 6px 8px; border-radius: 8px; font-size: 9.5px; line-height: 1.55;
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02);
}
.log-step { color: var(--text-3); flex: 0 0 auto; }
.log-text { color: var(--text-2); }
.log-item.block { border-color: rgba(251, 113, 133, 0.25); background: rgba(251, 113, 133, 0.05); }
.log-item.block .log-text { color: #ffb8c4; }
.log-item.wake { border-color: rgba(45, 212, 191, 0.25); background: rgba(45, 212, 191, 0.05); }
.log-item.wake .log-text { color: #9df3e7; }
.log-item.cpu { border-color: rgba(34, 211, 238, 0.22); }
.log-item.done { border-color: rgba(139, 92, 246, 0.25); }
.pv-empty { padding: 16px; text-align: center; font-size: 10px; color: var(--text-3); }

.lab-viz-col { display: flex; flex-direction: column; gap: 16px; }
.state-flow { display: flex; align-items: stretch; gap: 8px; }
.state-node {
  flex: 1; padding: 9px 10px; border-radius: 11px; border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.022); min-width: 0;
}
.state-node.ready { border-color: rgba(34, 211, 238, 0.24); background: rgba(34, 211, 238, 0.05); }
.state-node.run { border-color: rgba(139, 92, 246, 0.28); background: rgba(139, 92, 246, 0.06); }
.state-node.blocked { border-color: rgba(251, 113, 133, 0.26); background: rgba(251, 113, 133, 0.05); }
.state-node.done { border-color: rgba(45, 212, 191, 0.22); background: rgba(45, 212, 191, 0.04); }
.sn-head { display: flex; align-items: center; justify-content: space-between; font-size: 10px; color: var(--text-2); }
.sn-head b { font-size: 12px; color: var(--text); font-family: var(--font-mono); }
.sn-chips { display: flex; gap: 4px; flex-wrap: wrap; margin-top: 7px; min-height: 20px; }
.proc-chip {
  padding: 2px 6px; border-radius: 5px; border: 1px solid; font-size: 8.5px; font-family: var(--font-mono);
  background: rgba(255, 255, 255, 0.03);
}
.sn-none { font-size: 9px; color: var(--text-3); }
.state-arrow { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; color: var(--text-3); flex: 0 0 auto; }
.state-arrow span { font-size: 7.5px; white-space: nowrap; }
.state-block-row { display: flex; gap: 12px; align-items: stretch; margin-top: 10px; }
.state-block-row .state-node { flex: 0 0 160px; }
.state-legend { display: flex; flex-direction: column; justify-content: center; gap: 5px; font-size: 9px; color: var(--text-3); }
.lg-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-right: 4px; }
.lg-dot.run { background: #8b5cf6; }
.lg-dot.ready { background: #22d3ee; }
.lg-dot.done { background: #2dd4bf; }
.deadlock {
  display: flex; gap: 10px; align-items: flex-start; margin-top: 14px; padding: 11px 12px; border-radius: 10px;
  border: 1px solid rgba(251, 113, 133, 0.35); background: rgba(251, 113, 133, 0.07); color: #ffb8c4;
}
.dl-t { font-size: 11.5px; font-weight: 600; }
.dl-chain { font-size: 9.5px; margin-top: 4px; line-height: 1.6; word-break: break-all; }
.dl-fix { font-size: 9px; color: var(--text-3); margin-top: 4px; line-height: 1.6; }
.pv-success { display: flex; align-items: center; gap: 6px; margin-top: 14px; font-size: 10px; color: var(--mint); }
.sem-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 8px; }
.sem-card { padding: 9px 10px; border-radius: 10px; border: 1px solid rgba(45, 212, 191, 0.2); background: rgba(45, 212, 191, 0.04); }
.sem-card.zero { border-color: rgba(251, 113, 133, 0.28); background: rgba(251, 113, 133, 0.05); }
.sem-top { display: flex; align-items: center; justify-content: space-between; }
.sem-name { font-size: 10px; color: var(--text-2); }
.sem-val { font-size: 17px; color: var(--mint); font-family: var(--font-mono); }
.sem-card.zero .sem-val { color: #ffb8c4; }
.sem-row { display: flex; align-items: center; gap: 4px; font-size: 8.5px; color: var(--text-3); margin-top: 5px; flex-wrap: wrap; }
.sem-wait { padding: 1px 4px; border: 1px solid; border-radius: 4px; font-family: var(--font-mono); font-size: 8px; }
.dim { color: var(--text-3); }
</style>
