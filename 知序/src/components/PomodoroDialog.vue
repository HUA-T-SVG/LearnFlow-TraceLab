<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Pause, Play, RotateCcw, TimerReset, Check, Coffee } from 'lucide-vue-next'
import { useAppStore } from '@/stores/app'

const props = defineProps<{
  modelValue: boolean
  taskTitle?: string
  minutes?: number
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'complete', minutes: number): void
}>()

const store = useAppStore()
const total = ref((props.minutes || 25) * 60)
const remain = ref(total.value)
const running = ref(false)
let timer: number | undefined
const gradId = 'pomo-grad'

const mm = computed(() => String(Math.floor(remain.value / 60)).padStart(2, '0'))
const ss = computed(() => String(remain.value % 60).padStart(2, '0'))
const progress = computed(() => 1 - remain.value / total.value)
const radius = 86
const circ = 2 * Math.PI * radius

function tick() {
  if (remain.value <= 0) return
  remain.value -= 1
  if (remain.value === 0) finish(true)
}

function start() {
  if (running.value) return
  running.value = true
  timer = window.setInterval(tick, 1000)
}
function pause() {
  running.value = false
  if (timer) { clearInterval(timer); timer = undefined }
}
function reset() {
  pause()
  total.value = (props.minutes || 25) * 60
  remain.value = total.value
}
function beep() {
  if (!store.db.settings.sound) return
  try {
    const ctx = new AudioContext()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.connect(gain); gain.connect(ctx.destination)
    osc.frequency.value = 880
    gain.gain.setValueAtTime(0.08, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.8)
    osc.start(); osc.stop(ctx.currentTime + 0.8)
  } catch { /* ignore */ }
}
function finish(auto = false) {
  pause()
  const mins = Math.max(1, Math.round((total.value - remain.value) / 60))
  store.addStudyMinutes(mins)
  emit('complete', mins)
  beep()
  ElMessage.success(`${auto ? '专注完成' : '本段已记录'} · 本次专注 ${mins} 分钟`)
  remain.value = total.value
  emit('update:modelValue', false)
}

watch(() => props.modelValue, v => {
  if (v) {
    reset()
    setTimeout(start, 200)
  } else {
    pause()
  }
})
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <el-dialog
    :model-value="modelValue" width="420px" :show-close="true" class="pomo-dialog"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="pomo">
      <div class="pomo-eyebrow"><TimerReset :size="14" /> FOCUS SESSION</div>
      <div class="pomo-task">{{ taskTitle || '今日学习任务 · 深度专注' }}</div>

      <div class="pomo-ring">
        <svg width="210" height="210">
          <defs>
            <linearGradient :id="gradId" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#22d3ee" />
              <stop offset="1" stop-color="#a855f7" />
            </linearGradient>
          </defs>
          <circle cx="105" cy="105" :r="radius" fill="none" stroke="rgba(255,255,255,0.07)" stroke-width="7" />
          <circle
            cx="105" cy="105" :r="radius" fill="none" :stroke="`url(#${gradId})`" stroke-width="7"
            stroke-linecap="round" :stroke-dasharray="circ" :stroke-dashoffset="circ * (1 - progress)"
            transform="rotate(-90 105 105)" class="pomo-progress"
          />
        </svg>
        <div class="pomo-time">
          <div class="mono">{{ mm }}:{{ ss }}</div>
          <div class="tiny dim">{{ running ? '保持专注，勿切屏' : '已暂停' }}</div>
        </div>
      </div>

      <div class="pomo-actions">
        <button class="btn-primary" style="min-width: 108px; justify-content: center" @click="running ? pause() : start()">
          <component :is="running ? Pause : Play" :size="15" />
          {{ running ? '暂停' : '开始专注' }}
        </button>
        <button class="btn-ghost" @click="reset"><RotateCcw :size="14" /> 重置</button>
        <button class="btn-ghost" @click="finish(false)"><Check :size="14" /> 完成</button>
      </div>

      <div class="pomo-tip">
        <Coffee :size="13" />
        完成 1 个番茄钟后，系统会把专注时长写入今日统计，并同步给规划 Agent。
      </div>
    </div>
  </el-dialog>
</template>

<style scoped>
.pomo { display: flex; flex-direction: column; align-items: center; padding: 6px 4px 4px; }
.pomo-eyebrow { display: inline-flex; align-items: center; gap: 6px; font-size: 10px; letter-spacing: 0.18em; color: var(--cyan); font-family: var(--font-mono); }
.pomo-task { font-size: 14px; font-weight: 600; margin-top: 8px; text-align: center; }
.pomo-ring { position: relative; margin: 20px 0 16px; display: grid; place-items: center; }
.pomo-progress { transition: stroke-dashoffset 1s linear; filter: drop-shadow(0 0 10px rgba(34, 211, 238, 0.35)); }
.pomo-time { position: absolute; text-align: center; }
.pomo-time .mono { font-size: 38px; font-weight: 600; letter-spacing: -0.02em; }
.pomo-actions { display: flex; gap: 8px; }
.pomo-tip {
  display: flex; align-items: flex-start; gap: 7px; margin-top: 18px; padding: 10px 12px;
  font-size: 10.5px; color: var(--text-3); line-height: 1.6;
  border: 1px dashed var(--line); border-radius: 10px;
}
</style>
