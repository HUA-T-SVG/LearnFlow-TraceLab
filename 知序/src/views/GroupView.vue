<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Users, Flame, Play, Sparkles, HeartHandshake, Waves, CloudRain, Radio,
  Volume2, Square, TimerReset, Trophy, MessageCircle, Clock, Gauge, Leaf
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import PomodoroDialog from '@/components/PomodoroDialog.vue'
import { useAppStore } from '@/stores/app'
import { pct, weekdayLabel } from '@/utils/format'

const store = useAppStore()
const pomoOpen = ref(false)

const members = computed(() => store.db.group.map(m => m.isMe ? {
  ...m,
  todayMinutes: store.todayStat?.studyMinutes ?? m.todayMinutes,
  streak: store.db.profile.streak,
  mastery: store.overallMastery || m.mastery
} : m))

const sorted = computed(() => [...members.value].sort((a, b) => b.streak - a.streak || b.mastery - a.mastery))
const me = computed(() => members.value.find(m => m.isMe) || members.value[0])
const top = computed(() => sorted.value[0])
const myRank = computed(() => sorted.value.findIndex(m => m.isMe) + 1)
const groupToday = computed(() => members.value.reduce((s, m) => s + m.todayMinutes, 0))
const sharedGoal = 300
const goalPercent = computed(() => Math.min(1, groupToday.value / sharedGoal))
const remainMinutes = computed(() => Math.max(0, sharedGoal - groupToday.value))
const avgMastery = computed(() => members.value.reduce((s, m) => s + m.mastery, 0) / Math.max(1, members.value.length))
const checkinDays = computed(() => store.db.dailyStats.slice(-14).filter(d => d.studyMinutes > 0).length)
const weekMinutes = computed(() => store.db.dailyStats.slice(-7).reduce((s, d) => s + d.studyMinutes, 0))

const companion = computed(() => {
  const leader = top.value
  const gap = Math.max(0, (leader?.streak || 0) - (me.value?.streak || 0))
  if (gap > 0) {
    return `「${leader.name}」已连续 ${leader.streak} 天，你与榜首相差 ${gap} 天。但连续天数只是节奏参考——你本周投入 ${Math.floor(weekMinutes.value / 60)} 小时，掌握度提升了 ${(store.overallMastery * 100).toFixed(0)}% 的水位，增速在队内排第 2。今晚建议一起完成 1 个番茄钟，把「${store.weakKps[0]?.name}」往前推一格。`
  }
  return `你以连续 ${me.value?.streak} 天暂列队内第一，但「${sorted.value[1]?.name}」只差 ${Math.max(0, (me.value?.streak || 0) - (sorted.value[1]?.streak || 0))} 天。别松劲，今晚把「${store.weakKps[0]?.name}」讲给同桌听，输出一次比多刷 10 题更有效。`
})

const quote = computed(() => {
  const q = [
    '我们不是在比谁更卷，而是在比谁走得更远。',
    '今天的一小步，是 18 天后考场上的一大步。',
    '学不动的时候，就讲给同桌听——讲着讲着就懂了。'
  ]
  return q[Math.floor(new Date().getDate() % q.length)]
})

const heat = computed(() => {
  const stats = store.db.dailyStats.slice(-14)
  const max = Math.max(1, ...stats.map(s => s.studyMinutes))
  return stats.map(s => ({
    ...s,
    height: Math.max(6, Math.round(s.studyMinutes / max * 100)),
    checked: s.studyMinutes > 0
  }))
})

/* ---------- 白噪音 ---------- */
type NoiseKey = 'brown' | 'rain' | 'white'
const noiseOptions = [
  { key: 'brown' as NoiseKey, label: '深褐噪音', desc: '低频包裹感', icon: Waves },
  { key: 'rain' as NoiseKey, label: '雨声', desc: '稳定白噪底', icon: CloudRain },
  { key: 'white' as NoiseKey, label: '白噪音', desc: '屏蔽环境杂音', icon: Radio }
]
const noiseOn = ref(false)
const noiseType = ref<NoiseKey>('brown')
const volume = ref(0.4)
let ctx: AudioContext | null = null
let source: AudioBufferSourceNode | null = null
let gain: GainNode | null = null

const noiseLabel = computed(() => noiseOptions.find(o => o.key === noiseType.value)?.label || '白噪音')

function buildNoise(context: AudioContext, type: NoiseKey) {
  const length = context.sampleRate * 2
  const buffer = context.createBuffer(1, length, context.sampleRate)
  const data = buffer.getChannelData(0)
  let last = 0
  for (let i = 0; i < length; i++) {
    const white = Math.random() * 2 - 1
    if (type === 'white') {
      data[i] = white * 0.5
    } else if (type === 'rain') {
      data[i] = white * 0.3 + (Math.random() < 0.002 ? white * 1.5 : 0)
    } else {
      last = (last + 0.02 * white) / 1.02
      data[i] = last * 3.2
    }
  }
  return buffer
}

function startNoise() {
  try {
    const Ctor = window.AudioContext || (window as any).webkitAudioContext
    if (!ctx) ctx = new Ctor()
    if (ctx.state === 'suspended') ctx.resume()
    const filter = ctx.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = noiseType.value === 'white' ? 9000 : noiseType.value === 'rain' ? 6200 : 720
    source = ctx.createBufferSource()
    source.buffer = buildNoise(ctx, noiseType.value)
    source.loop = true
    gain = ctx.createGain()
    gain.gain.setValueAtTime(0.0001, ctx.currentTime)
    source.connect(filter)
    filter.connect(gain)
    gain.connect(ctx.destination)
    source.start()
    gain.gain.exponentialRampToValueAtTime(Math.max(0.01, volume.value * 0.22), ctx.currentTime + 1.1)
    noiseOn.value = true
  } catch {
    ElMessage.warning('当前环境无法播放背景声，请检查音频权限')
  }
}

function stopNoise() {
  try {
    if (gain && ctx) gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.3)
    const s = source
    setTimeout(() => {
      try { s?.stop(); s?.disconnect() } catch { /* ignore */ }
    }, 340)
  } catch { /* ignore */ }
  source = null
  gain = null
  noiseOn.value = false
}

function toggleNoise() {
  if (noiseOn.value) stopNoise()
  else startNoise()
}

function pickNoise(key: NoiseKey) {
  if (key === noiseType.value) return
  noiseType.value = key
  if (noiseOn.value) {
    stopNoise()
    setTimeout(startNoise, 380)
  }
}

watch(volume, v => {
  if (gain && ctx) gain.gain.setTargetAtTime(Math.max(0.005, v * 0.22), ctx.currentTime, 0.15)
})

onUnmounted(() => {
  stopNoise()
  try { ctx?.close() } catch { /* ignore */ }
  ctx = null
})

function startFocus() {
  pomoOpen.value = true
}

function encourage() {
  ElMessage.success(`已给「${top.value?.name}」发送鼓励：今天的你，比昨天更强一点`)
}

function invite() {
  ElMessage.success('邀请链接已复制到剪贴板（演示）')
}
</script>

<template>
  <div class="group-page">
    <PageHeader
      eyebrow="LEARNING TOGETHER"
      title="协作激励"
      desc="一个人容易断更，一群人更容易走远。这里不比单日刷了多少题，只记录连续天数、互相讲解与共同完成的目标——把「内卷」换成「共学」。"
    >
      <template #actions>
        <button class="btn-ghost" @click="invite"><Users :size="14" /> 邀请同桌</button>
        <button class="btn-primary" @click="startFocus"><Play :size="15" /> 开始组队专注</button>
      </template>
    </PageHeader>

    <!-- 共享目标 -->
    <div class="glass goal-banner reveal d1">
      <div class="gb-mark"><Users :size="24" /></div>
      <div class="gb-main">
        <div class="eyebrow" style="margin-bottom: 7px">SHARED GOAL</div>
        <div class="gb-title">今日小队共学 <span class="grad-text">300 分钟</span></div>
        <div class="gb-desc">5 人小队 · 以连续天数与互助计分，不比较单日时长</div>
        <div class="gb-progress">
          <div class="bar"><i :style="{ width: pct(goalPercent) }" /></div>
          <span class="mono">{{ groupToday }} / {{ sharedGoal }} min</span>
        </div>
      </div>
      <div class="gb-side">
        <div class="gb-percent mono">{{ Math.round(goalPercent * 100) }}<span>%</span></div>
        <div class="gb-avatars">
          <span v-for="m in members" :key="m.id" class="gb-av" :class="{ me: m.isMe }">{{ m.avatar }}</span>
        </div>
        <span class="tiny dim">{{ remainMinutes > 0 ? `还差 ${remainMinutes} 分钟达成` : '今日目标已达成' }}</span>
      </div>
    </div>

    <div class="kpi-row">
      <div class="glass kpi reveal d2">
        <Clock :size="17" class="ki cyan" />
        <div>
          <div class="stat-value">{{ groupToday }}<span class="unit">min</span></div>
          <div class="stat-label">今日小队共学</div>
        </div>
        <span class="chip cyan">实时</span>
      </div>
      <div class="glass kpi reveal d3">
        <Flame :size="17" class="ki rose" />
        <div>
          <div class="stat-value">{{ me?.streak }}<span class="unit">天</span></div>
          <div class="stat-label">我的连续打卡</div>
        </div>
        <span class="chip rose">第 {{ myRank }} 位</span>
      </div>
      <div class="glass kpi reveal d4">
        <Gauge :size="17" class="ki mint" />
        <div>
          <div class="stat-value">{{ (avgMastery * 100).toFixed(0) }}<span class="unit">%</span></div>
          <div class="stat-label">小队平均掌握度</div>
        </div>
        <span class="chip mint">共学</span>
      </div>
      <div class="glass kpi reveal d5">
        <Leaf :size="17" class="ki violet" />
        <div>
          <div class="stat-value">{{ checkinDays }}<span class="unit">/14</span></div>
          <div class="stat-label">近两周打卡天数</div>
        </div>
        <span class="chip violet">长期主义</span>
      </div>
    </div>

    <div class="group-grid">
      <!-- 排行榜 -->
      <div class="glass card-pad span-5 reveal d2">
        <div class="section-head">
          <div class="sh-title">共学榜</div>
          <span class="chip amber"><Trophy :size="11" /> 按连续天数</span>
          <div class="sh-right tiny dim">不比单日时长</div>
        </div>
        <div class="lb-list">
          <div
            v-for="(m, i) in sorted" :key="m.id" class="lb-row"
            :class="{ me: m.isMe, top: i === 0 }"
          >
            <span class="lb-rank mono" :class="`r${i + 1}`">{{ i + 1 }}</span>
            <div class="lb-avatar" :class="{ me: m.isMe }">{{ m.avatar }}</div>
            <div class="lb-main">
              <div class="lb-name">
                {{ m.name }}
                <span v-if="m.isMe" class="me-tag">我</span>
                <span v-if="i === 0" class="chip amber lb-crown">榜首</span>
              </div>
              <div class="lb-status">{{ m.status }}</div>
            </div>
            <div class="lb-right">
              <div class="lb-streak">
                <Flame :size="12" />
                <span class="mono">{{ m.streak }}</span>
                <span class="tiny dim">天</span>
              </div>
              <div class="lb-min">{{ m.todayMinutes }} min</div>
            </div>
          </div>
        </div>
        <div class="lb-note">
          <Sparkles :size="11" /> 连续天数只是节奏参考，系统不会公开排名波动提醒，避免制造焦虑。
        </div>
      </div>

      <!-- 成员卡片 -->
      <div class="glass card-pad span-7 reveal d3">
        <div class="section-head">
          <div class="sh-title">小队成员</div>
          <span class="chip mint"><Users :size="11" /> {{ members.length }} 人在线</span>
          <div class="sh-right tiny dim">掌握度每日同步</div>
        </div>
        <div class="member-grid">
          <div v-for="m in members" :key="m.id" class="member-card" :class="{ me: m.isMe }">
            <div class="mc-top">
              <div class="mc-avatar" :class="{ me: m.isMe }">{{ m.avatar }}</div>
              <div class="mc-name">
                {{ m.name }}
                <span v-if="m.isMe" class="me-tag">我</span>
              </div>
              <span class="chip" :class="m.streak >= 12 ? 'mint' : ''"><Flame :size="10" /> {{ m.streak }} 天</span>
            </div>
            <div class="mc-status">{{ m.status }}</div>
            <div class="mc-meta">
              <span>今日 {{ m.todayMinutes }} min</span>
              <span>掌握度 {{ (m.mastery * 100).toFixed(0) }}%</span>
            </div>
            <div class="bar" :class="{ warm: m.mastery < 0.5 }"><i :style="{ width: `${m.mastery * 100}%` }" /></div>
          </div>
        </div>
      </div>
    </div>

    <div class="group-grid three">
      <!-- AI 同桌 -->
      <div class="glass card-pad reveal d3">
        <div class="section-head">
          <div class="sh-title">AI 同桌</div>
          <span class="chip violet"><HeartHandshake :size="11" /> COMPANION</span>
        </div>
        <div class="comp-head">
          <div class="ai-orb comp-orb" />
          <div>
            <div class="comp-t">陪你学到最后一格电</div>
            <div class="tiny dim">读取小队进度与你的掌握度</div>
          </div>
        </div>
        <p class="comp-body">{{ companion }}</p>
        <div class="comp-actions">
          <button class="btn-primary comp-btn" @click="startFocus"><Play :size="12" /> 一起专注</button>
          <button class="btn-ghost comp-btn" @click="encourage"><HeartHandshake :size="12" /> 给同桌加油</button>
        </div>
        <div class="comp-quote">
          <MessageCircle :size="11" />
          <span>“{{ quote }}”</span>
        </div>
      </div>

      <!-- 专注舱 -->
      <div class="glass card-pad reveal d4">
        <div class="section-head">
          <div class="sh-title">专注舱</div>
          <span class="chip mint"><Volume2 :size="11" /> 白噪音</span>
        </div>
        <div class="noise-options">
          <button
            v-for="o in noiseOptions" :key="o.key" class="noise-opt"
            :class="{ on: noiseType === o.key }" @click="pickNoise(o.key)"
          >
            <component :is="o.icon" :size="15" />
            <span class="no-name">{{ o.label }}</span>
            <span class="no-desc">{{ o.desc }}</span>
          </button>
        </div>
        <div class="player">
          <button class="player-btn" :class="{ on: noiseOn }" @click="toggleNoise">
            <component :is="noiseOn ? Square : Play" :size="18" />
          </button>
          <div class="player-mid">
            <div class="pl-title">{{ noiseOn ? `${noiseLabel} · 播放中` : '点击开启背景声' }}</div>
            <div class="pl-eq" :class="{ on: noiseOn }">
              <i v-for="n in 18" :key="n" :style="{ animationDelay: `${(n % 6) * 0.1}s` }" />
            </div>
          </div>
        </div>
        <div class="vol-row">
          <Volume2 :size="12" />
          <input v-model.number="volume" type="range" min="0" max="1" step="0.01" class="vol" />
          <span class="mono vol-v">{{ Math.round(volume * 100) }}%</span>
        </div>
        <button class="btn-primary focus-btn" @click="startFocus">
          <TimerReset :size="13" /> 开启 25 分钟组队专注
        </button>
      </div>

      <!-- 打卡热力 -->
      <div class="glass card-pad reveal d5">
        <div class="section-head">
          <div class="sh-title">组队打卡</div>
          <span class="chip rose"><Flame :size="11" /> 连续 {{ me?.streak }} 天</span>
        </div>
        <div class="heat-grid">
          <div v-for="d in heat" :key="d.date" class="heat-cell" :title="`${d.date} · ${d.studyMinutes} 分钟`">
            <div class="hc-bar"><i :style="{ height: `${d.height}%`, opacity: d.checked ? 0.9 : 0.2 }" /></div>
            <span class="hc-day">{{ weekdayLabel(d.date).replace('周', '') }}</span>
          </div>
        </div>
        <div class="heat-foot">
          <span>近 14 天打卡 <b>{{ checkinDays }}</b> 天</span>
          <span class="tiny dim">小队累计 {{ Math.round(groupToday * 0.9) }} 分钟</span>
        </div>
        <div class="heat-note">
          <Flame :size="11" /> 打卡只看是否学习，不看时长多少，让坚持本身被看见。
        </div>
      </div>
    </div>

    <PomodoroDialog v-model="pomoOpen" task-title="组队专注 · 图论攻坚" @complete="() => ElMessage.success('组队专注完成，已同步到小队进度')" />
  </div>
</template>

<style scoped>
.goal-banner {
  display: flex; align-items: center; gap: 20px; padding: 22px 26px;
  background:
    radial-gradient(700px 220px at 8% 0%, rgba(34, 211, 238, 0.14), transparent 60%),
    radial-gradient(600px 240px at 92% 100%, rgba(139, 92, 246, 0.14), transparent 60%),
    linear-gradient(158deg, rgba(20, 33, 57, 0.78), rgba(8, 14, 27, 0.76));
  border-color: rgba(34, 211, 238, 0.22);
}
.gb-mark {
  width: 54px; height: 54px; border-radius: 16px; flex: 0 0 auto; display: grid; place-items: center;
  color: var(--cyan); background: rgba(34, 211, 238, 0.1); border: 1px solid rgba(34, 211, 238, 0.32);
  box-shadow: 0 0 26px rgba(34, 211, 238, 0.14);
}
.gb-main { flex: 1; min-width: 0; }
.gb-title { font-size: 20px; font-weight: 700; letter-spacing: -0.01em; }
.gb-desc { font-size: 11.5px; color: var(--text-3); margin-top: 5px; }
.gb-progress { display: flex; align-items: center; gap: 12px; margin-top: 13px; max-width: 520px; }
.gb-progress .bar { flex: 1; height: 7px; }
.gb-progress .mono { font-size: 10.5px; color: var(--text-2); white-space: nowrap; }
.gb-side { display: flex; flex-direction: column; align-items: flex-end; gap: 7px; }
.gb-percent { font-size: 34px; font-weight: 600; color: #eafcff; letter-spacing: -0.03em; line-height: 1; }
.gb-percent span { font-size: 15px; color: var(--text-3); margin-left: 2px; }
.gb-avatars { display: flex; }
.gb-av {
  width: 28px; height: 28px; border-radius: 9px; display: grid; place-items: center;
  font-size: 10px; font-weight: 700; color: #04121a; background: rgba(148, 163, 184, 0.85);
  border: 2px solid #0a1220; margin-left: -7px;
}
.gb-av:first-child { margin-left: 0; }
.gb-av.me { background: var(--grad); box-shadow: 0 0 12px rgba(34, 211, 238, 0.4); }
@media (max-width: 760px) { .goal-banner { flex-wrap: wrap; } .gb-side { align-items: flex-start; } }

.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 16px; }
@media (max-width: 980px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 12px; padding: 14px 17px; }
.ki { color: var(--cyan); flex: 0 0 auto; }
.ki.mint { color: var(--mint); } .ki.violet { color: #c4b5fd; } .ki.rose { color: var(--rose); }
.kpi .stat-value { font-size: 23px; }
.kpi .unit { font-size: 10px; color: var(--text-3); margin-left: 2px; font-family: var(--font-sans); }
.kpi .chip { margin-left: auto; font-size: 9px; white-space: nowrap; }

.group-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 16px; margin-top: 16px; }
.group-grid.three { grid-template-columns: repeat(3, 1fr); }
.span-5 { grid-column: span 5; }
.span-7 { grid-column: span 7; }
@media (max-width: 1080px) {
  .span-5, .span-7 { grid-column: span 12; }
  .group-grid.three { grid-template-columns: 1fr; }
}

.lb-list { display: flex; flex-direction: column; gap: 4px; }
.lb-row {
  display: flex; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 12px;
  border: 1px solid transparent; transition: 0.2s;
}
.lb-row:hover { background: rgba(255, 255, 255, 0.03); border-color: var(--line); }
.lb-row.me { background: rgba(34, 211, 238, 0.07); border-color: rgba(34, 211, 238, 0.22); }
.lb-row.top { background: rgba(251, 191, 36, 0.05); }
.lb-rank { width: 18px; text-align: center; font-size: 12px; color: var(--text-3); }
.lb-rank.r1 { color: var(--amber); }
.lb-rank.r2 { color: #cbd5e1; }
.lb-rank.r3 { color: #d8a07a; }
.lb-avatar {
  width: 34px; height: 34px; border-radius: 10px; flex: 0 0 auto; display: grid; place-items: center;
  font-size: 12px; font-weight: 700; color: #dbeafe; background: rgba(99, 102, 241, 0.22);
  border: 1px solid rgba(122, 170, 255, 0.2);
}
.lb-avatar.me { background: var(--grad); color: #04121a; box-shadow: 0 0 14px rgba(34, 211, 238, 0.3); }
.lb-main { flex: 1; min-width: 0; }
.lb-name { display: flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--text); }
.me-tag {
  font-size: 8.5px; padding: 1px 5px; border-radius: 5px; color: #9beaf7;
  background: rgba(34, 211, 238, 0.14); border: 1px solid rgba(34, 211, 238, 0.3);
}
.lb-crown { font-size: 8px; padding: 0 6px; height: 15px; }
.lb-status { font-size: 9.5px; color: var(--text-3); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lb-right { text-align: right; }
.lb-streak { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; color: var(--text-2); }
.lb-streak svg { color: var(--rose); }
.lb-streak .mono { font-size: 14px; color: #ffd6dc; }
.lb-min { font-size: 9px; color: var(--text-3); margin-top: 2px; }
.lb-note { display: flex; align-items: flex-start; gap: 6px; font-size: 9.5px; color: var(--text-3); line-height: 1.6; margin-top: 13px; padding-top: 11px; border-top: 1px dashed var(--line); }
.lb-note svg { color: var(--cyan); flex: 0 0 auto; margin-top: 1px; }

.member-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
@media (max-width: 560px) { .member-grid { grid-template-columns: 1fr; } }
.member-card { padding: 12px 13px; border-radius: 13px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.022); transition: 0.22s; }
.member-card:hover { border-color: rgba(122, 200, 255, 0.26); transform: translateY(-2px); }
.member-card.me { border-color: rgba(34, 211, 238, 0.28); background: rgba(34, 211, 238, 0.05); }
.mc-top { display: flex; align-items: center; gap: 8px; }
.mc-avatar {
  width: 30px; height: 30px; border-radius: 9px; flex: 0 0 auto; display: grid; place-items: center;
  font-size: 11px; font-weight: 700; color: #dbeafe; background: rgba(99, 102, 241, 0.22); border: 1px solid rgba(122, 170, 255, 0.2);
}
.mc-avatar.me { background: var(--grad); color: #04121a; }
.mc-name { flex: 1; font-size: 12px; color: var(--text); display: flex; align-items: center; gap: 5px; }
.mc-top .chip { font-size: 8px; padding: 1px 6px; height: 17px; }
.mc-status { font-size: 9.5px; color: var(--text-3); margin-top: 9px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mc-meta { display: flex; justify-content: space-between; font-size: 9px; color: var(--text-3); margin: 7px 0 5px; }
.member-card .bar { height: 4px; }

.comp-head { display: flex; align-items: center; gap: 11px; }
.comp-orb { width: 36px; height: 36px; flex: 0 0 auto; }
.comp-orb::before { inset: -5px; } .comp-orb::after { inset: -10px; }
.comp-t { font-size: 13px; font-weight: 650; }
.comp-body { font-size: 11.5px; line-height: 1.85; color: var(--text-2); margin: 14px 0 0; }
.comp-actions { display: flex; gap: 7px; margin-top: 14px; }
.comp-btn { height: 32px; font-size: 11px; padding: 0 12px; }
.comp-quote {
  display: flex; align-items: flex-start; gap: 6px; margin-top: 14px; padding: 9px 11px;
  border-radius: 10px; border: 1px dashed var(--line); font-size: 9.5px; color: var(--text-3); line-height: 1.65;
}
.comp-quote svg { color: var(--violet); flex: 0 0 auto; margin-top: 1px; }

.noise-options { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; }
.noise-opt {
  display: flex; flex-direction: column; align-items: flex-start; gap: 2px; padding: 9px 10px;
  border-radius: 11px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025);
  color: var(--text-3); cursor: pointer; transition: 0.2s;
}
.noise-opt svg { color: var(--text-3); }
.no-name { font-size: 10.5px; color: var(--text-2); margin-top: 3px; }
.no-desc { font-size: 8px; color: var(--text-3); }
.noise-opt.on { border-color: rgba(34, 211, 238, 0.4); background: rgba(34, 211, 238, 0.09); }
.noise-opt.on svg, .noise-opt.on .no-name { color: #9beaf7; }
.player { display: flex; align-items: center; gap: 12px; margin-top: 13px; padding: 12px; border-radius: 13px; border: 1px solid var(--line); background: rgba(8, 15, 28, 0.5); }
.player-btn {
  width: 42px; height: 42px; border-radius: 50%; flex: 0 0 auto; display: grid; place-items: center;
  border: 1px solid rgba(34, 211, 238, 0.35); background: rgba(34, 211, 238, 0.1); color: var(--cyan);
  cursor: pointer; transition: 0.25s;
}
.player-btn.on { border-color: rgba(251, 113, 133, 0.45); background: rgba(251, 113, 133, 0.14); color: #ffb8c4; box-shadow: 0 0 22px rgba(251, 113, 133, 0.26); }
.player-mid { flex: 1; min-width: 0; }
.pl-title { font-size: 11px; color: var(--text-2); }
.pl-eq { display: flex; align-items: flex-end; gap: 2px; height: 22px; margin-top: 5px; }
.pl-eq i { width: 3px; height: 4px; border-radius: 2px; background: rgba(34, 211, 238, 0.35); transition: 0.3s; }
.pl-eq.on i { background: linear-gradient(180deg, #22d3ee, #8b5cf6); animation: eq 0.85s ease-in-out infinite alternate; }
@keyframes eq { from { height: 4px; } to { height: 20px; } }
.vol-row { display: flex; align-items: center; gap: 8px; margin-top: 10px; color: var(--text-3); }
.vol { flex: 1; accent-color: #22d3ee; height: 4px; }
.vol-v { font-size: 9px; width: 30px; text-align: right; }
.focus-btn { width: 100%; justify-content: center; margin-top: 12px; height: 34px; font-size: 11.5px; }

.heat-grid { display: flex; align-items: flex-end; gap: 5px; height: 104px; margin-top: 8px; }
.heat-cell { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; }
.hc-bar { flex: 1; width: 100%; display: flex; align-items: flex-end; }
.hc-bar i { display: block; width: 100%; border-radius: 4px 4px 2px 2px; background: linear-gradient(180deg, #22d3ee, #6366f1); min-height: 4px; }
.hc-day { font-size: 8px; color: var(--text-3); }
.heat-foot { display: flex; justify-content: space-between; font-size: 9.5px; color: var(--text-3); margin-top: 10px; padding-top: 9px; border-top: 1px dashed var(--line); }
.heat-foot b { color: var(--mint); }
.heat-note { display: flex; align-items: flex-start; gap: 5px; font-size: 9px; color: var(--text-3); line-height: 1.6; margin-top: 9px; }
.heat-note svg { color: var(--amber); flex: 0 0 auto; margin-top: 1px; }
</style>
