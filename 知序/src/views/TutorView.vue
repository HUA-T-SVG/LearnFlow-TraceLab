<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Send, Sparkles, ShieldCheck, Layers, Database, Search, Cpu, Bot, User,
  ChevronRight, Quote, RefreshCw, Plus, MessageSquare, Brain, Trash2, Download,
  Lightbulb, CircleDot, ArrowRight, Clock, Gauge
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import { useAppStore } from '@/stores/app'
import { renderMarkdown, downloadText, relativeTime } from '@/utils/format'
import type { Citation, ChatMessage } from '@/types'

const store = useAppStore()
const route = useRoute()
const router = useRouter()

const input = ref('')
const depth = ref<1 | 2 | 3>(2)
const socratic = ref(false)
const generating = ref(false)
const chatRef = ref<HTMLElement>()
const citeOpen = ref(false)
const citeStart = ref(0)
const activeCitations = ref<Citation[]>([])
let streamTimer: number | undefined
let booted = false

const messages = computed(() => store.db.messages)
const latestAssistant = computed(() => [...messages.value].reverse().find(m => m.role === 'assistant' && !m.streaming))
const latestCitations = computed(() => latestAssistant.value?.citations || [])
const recentQuestions = computed(() => messages.value.filter(m => m.role === 'user').slice(-4).reverse())

const suggestions = [
  'Dijkstra 为什么不能处理负权边？',
  '用生活类比讲清楚 Prim 和 Kruskal 的区别',
  '根据我的薄弱点，给我出一道最短路径的题',
  '快速排序在什么情况下退化成 O(n²)？'
]

const depthLabel: Record<number, string> = { 1: '入门', 2: '巩固', 3: '冲刺' }

const agents = computed(() => [
  { name: '解析 Agent', desc: '版面还原 · 切片', active: false, icon: Database },
  { name: '图谱 Agent', desc: '实体对齐 · 关系', active: false, icon: Layers },
  { name: '教练 Agent', desc: '检索 · 讲解 · 追问', active: generating.value, icon: Brain },
  { name: '命题 Agent', desc: '命题 · 批改', active: false, icon: MessageSquare },
  { name: '复盘 Agent', desc: '统计 · 报告', active: false, icon: Gauge }
])

function scrollBottom() {
  nextTick(() => {
    if (chatRef.value) chatRef.value.scrollTop = chatRef.value.scrollHeight
  })
}

function send(text?: string) {
  if (generating.value) return
  const content = (text ?? input.value).trim()
  if (!content) return
  input.value = ''
  const msg = store.sendTutorMessage(content, depth.value, socratic.value)
  const full = msg.content
  msg.content = ''
  msg.streaming = true
  generating.value = true
  let i = 0
  scrollBottom()
  if (streamTimer) clearInterval(streamTimer)
  streamTimer = window.setInterval(() => {
    i += 6 + Math.floor(Math.random() * 7)
    msg.content = full.slice(0, i)
    if (i % 36 < 10) scrollBottom()
    if (i >= full.length) {
      msg.content = full
      msg.streaming = false
      generating.value = false
      if (streamTimer) clearInterval(streamTimer)
      scrollBottom()
    }
  }, 26)
}

function useSuggestion(s: string) {
  input.value = s
  send(s)
}

function pickHistory(q: string) {
  input.value = q
}

function openCitation(msg: ChatMessage, e: MouseEvent) {
  const el = (e.target as HTMLElement).closest('.cite-ref') as HTMLElement | null
  if (!el || !msg.citations?.length) return
  const idx = Number(el.dataset.idx || '1') - 1
  citeStart.value = Math.max(0, idx)
  activeCitations.value = msg.citations
  citeOpen.value = true
}

function clearChat() {
  if (streamTimer) clearInterval(streamTimer)
  generating.value = false
  store.clearMessages()
  ElMessage.success('会话已清空，学习状态与资料不会丢失')
}

function exportChat() {
  const text = messages.value.map(m => `${m.role === 'user' ? '我' : '知序 AI'}：\n${m.content}\n`).join('\n---\n\n')
  downloadText(`learnflow-tutor-${store.today}.md`, text)
  ElMessage.success('对话已导出为 Markdown')
}

function bootFromQuery() {
  const kpId = route.query.kp as string
  const q = route.query.q as string
  if (kpId) {
    const k = store.kp(kpId)
    if (k) { input.value = `请讲解「${k.name}」，结合我的资料和当前掌握度。`; send() }
  } else if (q) {
    input.value = `请解释这段资料：${q}`
    send()
  }
}

onMounted(() => {
  scrollBottom()
  if (!booted) {
    booted = true
    setTimeout(bootFromQuery, 500)
  }
})
onUnmounted(() => { if (streamTimer) clearInterval(streamTimer) })

watch(() => route.query, () => {
  if (!generating.value) bootFromQuery()
})
</script>

<template>
  <div class="tutor-page">
    <PageHeader
      eyebrow="TUTOR AGENT"
      title="AI 私教"
      desc="基于你自己的资料作答，每段结论标注来源页码；支持分层讲解、苏格拉底追问与引用合法性校验。"
    >
      <template #actions>
        <button class="btn-ghost" @click="exportChat"><Download :size="14" /> 导出对话</button>
        <button class="btn-ghost" @click="clearChat"><Trash2 :size="14" /> 清空</button>
        <button class="btn-primary" @click="useSuggestion('根据我当前最薄弱的三个知识点，安排今天的讲解顺序。')">
          <Sparkles :size="15" /> 让我问最薄弱点
        </button>
      </template>
    </PageHeader>

    <div class="tutor-grid">
      <aside class="left-col">
        <div class="glass card-pad side-card">
          <button class="btn-primary new-chat" @click="clearChat"><Plus :size="14" /> 新会话</button>
          <div class="side-title">最近提问</div>
          <div class="history-list">
            <div v-for="q in recentQuestions" :key="q.id" class="history-item" @click="pickHistory(q.content)">
              <MessageSquare :size="12" />
              <span>{{ q.content.slice(0, 22) }}{{ q.content.length > 22 ? '…' : '' }}</span>
            </div>
            <div v-if="!recentQuestions.length" class="tiny dim" style="padding: 6px 4px">还没有提问记录</div>
          </div>
          <div class="side-title">推荐追问</div>
          <div class="history-list">
            <div v-for="s in suggestions.slice(0, 3)" :key="s" class="history-item" @click="pickHistory(s)">
              <Lightbulb :size="12" />
              <span>{{ s.slice(0, 20) }}…</span>
            </div>
          </div>
        </div>

        <div class="glass card-pad side-card">
          <div class="side-title" style="margin-top: 0">智能体编排</div>
          <div v-for="a in agents" :key="a.name" class="agent-row">
            <div class="agent-icon" :class="{ running: a.active }"><component :is="a.icon" :size="13" /></div>
            <div class="agent-main">
              <div class="agent-name">{{ a.name }}</div>
              <div class="agent-desc">{{ a.desc }}</div>
            </div>
            <span class="agent-state" :class="{ running: a.active }">
              <span class="as-dot" />{{ a.active ? '运行中' : '待命' }}
            </span>
          </div>
          <div class="orchestrate-note">
            编排器按学习状态路由，单个请求可串联多个智能体。
          </div>
        </div>
      </aside>

      <section class="glass chat-card">
        <div class="chat-top">
          <div class="ct-left">
            <div class="ai-orb chat-orb" />
            <div>
              <div class="ct-name">知序私教 <span class="chip mint">在线</span></div>
              <div class="ct-sub">LearnFlow-Local-7B · 引用强制 · 上下文 32k</div>
            </div>
          </div>
          <div class="ct-right">
            <span class="chip cyan"><ShieldCheck :size="11" /> 回答可溯源</span>
            <span class="chip"><Cpu :size="11" /> 本地推理</span>
          </div>
        </div>

        <div ref="chatRef" class="chat-body">
          <div v-for="msg in messages" :key="msg.id" class="msg" :class="msg.role">
            <div v-if="msg.role === 'assistant'" class="msg-avatar"><div class="ai-orb msg-orb" /></div>
            <div v-else class="msg-avatar user-avatar">{{ store.db.profile.avatar }}</div>

            <div class="msg-main">
              <div class="msg-meta">
                <span class="msg-who">{{ msg.role === 'assistant' ? '知序私教' : store.db.profile.name }}</span>
                <span class="chip" v-if="msg.role === 'assistant'">{{ msg.model || 'LearnFlow-Local-7B' }}</span>
                <span v-if="msg.depth" class="chip">{{ depthLabel[msg.depth] }}</span>
                <span class="tiny dim">{{ relativeTime(msg.createdAt) }}</span>
              </div>

              <div class="msg-bubble" :class="{ user: msg.role === 'user' }">
                <div class="rich" v-html="renderMarkdown(msg.content)" @click="openCitation(msg, $event)" />
                <span v-if="msg.streaming" class="caret" />
              </div>

              <template v-if="msg.role === 'assistant' && !msg.streaming">
                <div v-if="msg.citations?.length" class="msg-cites">
                  <button
                    v-for="(c, i) in msg.citations" :key="c.chunkId" class="mc-item"
                    @click="activeCitations = msg.citations!; citeStart = i; citeOpen = true"
                  >
                    <span class="mc-idx mono">{{ i + 1 }}</span>
                    <span class="mc-title">{{ c.heading }}</span>
                    <span class="mc-page mono">P{{ c.page }}</span>
                  </button>
                </div>
                <div v-if="msg.followups?.length" class="followups">
                  <span class="tiny dim">继续追问</span>
                  <button v-for="f in msg.followups" :key="f" class="followup" @click="useSuggestion(f)">
                    {{ f }} <ArrowRight :size="11" />
                  </button>
                </div>
              </template>
            </div>
          </div>

          <div v-if="messages.length === 1" class="suggest-grid">
            <button v-for="s in suggestions" :key="s" class="suggest-card" @click="useSuggestion(s)">
              <Quote :size="14" />
              <span>{{ s }}</span>
              <ArrowRight :size="12" />
            </button>
          </div>
        </div>

        <div class="composer">
          <el-input
            v-model="input" type="textarea" :autosize="{ minRows: 1, maxRows: 4 }"
            placeholder="问一个具体问题，我会先检索你的资料，再标注页码作答…"
            @keydown.ctrl.enter.prevent="send()"
          />
          <div class="composer-bar">
            <el-radio-group v-model="depth" size="small">
              <el-radio-button :label="1">入门</el-radio-button>
              <el-radio-button :label="2">巩固</el-radio-button>
              <el-radio-button :label="3">冲刺</el-radio-button>
            </el-radio-group>
            <div class="socratic-toggle" :class="{ on: socratic }" @click="socratic = !socratic">
              <Brain :size="12" /> 苏格拉底
              <span class="toggle-dot" />
            </div>
            <span class="tiny dim" style="margin-left: auto">Ctrl + Enter</span>
            <button class="btn-primary send-btn" :disabled="!input.trim() || generating" @click="send()">
              <RefreshCw v-if="generating" :size="14" class="spin" />
              <Send v-else :size="14" />
              {{ generating ? '生成中' : '发送' }}
            </button>
          </div>
        </div>
      </section>

      <aside class="right-col">
        <div class="glass card-pad ctx-card">
          <div class="section-head">
            <div class="sh-title">检索上下文</div>
            <span class="chip cyan"><Search :size="11" /> RAG</span>
          </div>
          <div class="pipe">
            <div class="pipe-step">
              <div class="ps-top"><span>向量召回</span><span class="mono">Top 20</span></div>
              <div class="ps-bar"><i style="width: 92%" /></div>
            </div>
            <div class="pipe-step">
              <div class="ps-top"><span>关键词召回</span><span class="mono">Top 20</span></div>
              <div class="ps-bar"><i style="width: 84%" /></div>
            </div>
            <div class="pipe-step">
              <div class="ps-top"><span>RRF 融合</span><span class="mono">Top 5</span></div>
              <div class="ps-bar"><i style="width: 76%" /></div>
            </div>
          </div>
          <div class="divider" style="margin: 14px 0" />
          <div class="ctx-sub">本轮引用 <span class="mono">{{ latestCitations.length }}</span></div>
          <div v-if="latestCitations.length" class="ctx-list">
            <div
              v-for="(c, i) in latestCitations" :key="c.chunkId" class="ctx-item"
              @click="activeCitations = latestCitations; citeStart = i; citeOpen = true"
            >
              <span class="ctx-idx mono">{{ i + 1 }}</span>
              <div class="ctx-main">
                <div class="ctx-title">{{ c.heading }}</div>
                <div class="ctx-meta">{{ c.materialTitle }} · P{{ c.page }}</div>
              </div>
              <ChevronRight :size="12" class="dim" />
            </div>
          </div>
          <div v-else class="empty-hint" style="padding: 20px">提问后展示检索到的资料切片</div>
          <div class="verify-row">
            <ShieldCheck :size="13" />
            引用编号均已在本次检索结果中校验
          </div>
        </div>

        <div class="glass card-pad state-card">
          <div class="section-head">
            <div class="sh-title">学习状态回写</div>
            <span class="chip mint">实时</span>
          </div>
          <div v-for="k in store.weakKps.slice(0, 3)" :key="k.id" class="state-item">
            <div class="si-top">
              <span>{{ k.name }}</span>
              <span class="mono" :style="{ color: k.mastery < 0.3 ? '#fb7185' : k.mastery < 0.6 ? '#fbbf24' : '#2dd4bf' }">{{ (k.mastery * 100).toFixed(0) }}%</span>
            </div>
            <div class="bar warm"><i :style="{ width: `${k.mastery * 100}%` }" /></div>
          </div>
          <div class="state-note">
            讲解结束后，系统会根据追问与作答继续更新掌握度，而不是停留在一次问答。
          </div>
        </div>

        <div class="glass card-pad cost-card">
          <div class="section-head">
            <div class="sh-title">调用计量</div>
            <span class="chip">{{ store.db.settings.engine === 'local' ? '本地' : '云端' }}</span>
          </div>
          <div class="cost-grid">
            <div><span class="cg-v mono">{{ store.db.usage.calls }}</span><span class="cg-l">调用</span></div>
            <div><span class="cg-v mono">¥{{ store.db.usage.costYuan.toFixed(2) }}</span><span class="cg-l">今日成本</span></div>
            <div><span class="cg-v mono">{{ (store.db.usage.cacheHitRate * 100).toFixed(0) }}%</span><span class="cg-l">缓存命中</span></div>
          </div>
          <div class="tiny dim" style="margin-top: 8px; display:flex; align-items:center; gap:5px">
            <Clock :size="11" /> 模型分级路由 · 高频任务走轻量模型
          </div>
        </div>
      </aside>
    </div>

    <CitationDrawer v-model="citeOpen" :citations="activeCitations" :start-index="citeStart" @locate="router.push('/materials')" />
  </div>
</template>

<style scoped>
.tutor-grid { display: grid; grid-template-columns: 224px 1fr 296px; gap: 16px; align-items: stretch; }
@media (max-width: 1320px) { .tutor-grid { grid-template-columns: 208px 1fr; } .right-col { display: none; } }
@media (max-width: 960px) { .tutor-grid { grid-template-columns: 1fr; } .left-col { display: none; } }

.left-col { display: flex; flex-direction: column; gap: 16px; }
.side-card { padding: 15px; }
.new-chat { width: 100%; justify-content: center; height: 36px; font-size: 12px; }
.side-title { font-size: 10px; letter-spacing: 0.12em; color: var(--text-3); text-transform: uppercase; margin: 18px 0 8px; }
.history-list { display: flex; flex-direction: column; gap: 2px; }
.history-item { display: flex; align-items: center; gap: 7px; padding: 7px 8px; border-radius: 8px; cursor: pointer; font-size: 10.5px; color: var(--text-2); }
.history-item:hover { background: rgba(255,255,255,0.04); color: var(--text); }
.history-item span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.agent-row { display: flex; align-items: center; gap: 8px; padding: 7px 4px; }
.agent-icon { width: 26px; height: 26px; border-radius: 8px; display: grid; place-items: center; background: rgba(255,255,255,0.04); color: var(--text-3); flex: 0 0 auto; }
.agent-icon.running { background: rgba(34,211,238,0.12); color: var(--cyan); box-shadow: 0 0 14px rgba(34,211,238,0.2); }
.agent-name { font-size: 10.5px; color: var(--text-2); }
.agent-desc { font-size: 8.5px; color: var(--text-3); margin-top: 1px; }
.agent-state { margin-left: auto; display: inline-flex; align-items: center; gap: 4px; font-size: 8.5px; color: var(--text-3); }
.as-dot { width: 4px; height: 4px; border-radius: 50%; background: var(--text-3); }
.agent-state.running { color: var(--mint); }
.agent-state.running .as-dot { background: var(--mint); box-shadow: 0 0 6px var(--mint); animation: breathe 1.4s infinite; }
.orchestrate-note { font-size: 9px; color: var(--text-3); line-height: 1.7; margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--line); }

.chat-card { display: flex; flex-direction: column; min-height: 680px; max-height: calc(100vh - 190px); overflow: hidden; }
.chat-top { display: flex; align-items: center; gap: 12px; padding: 15px 18px; border-bottom: 1px solid var(--line); }
.chat-orb { width: 36px; height: 36px; flex: 0 0 auto; }
.chat-orb::before { inset: -4px; } .chat-orb::after { inset: -8px; }
.ct-name { font-size: 13px; font-weight: 600; display: flex; align-items: center; gap: 7px; }
.ct-sub { font-size: 9.5px; color: var(--text-3); margin-top: 3px; }
.ct-right { margin-left: auto; display: flex; gap: 6px; }
.chat-body { flex: 1; overflow-y: auto; padding: 20px 22px 10px; }
.msg { display: flex; gap: 11px; margin-bottom: 22px; }
.msg.user { flex-direction: row-reverse; }
.msg-avatar { flex: 0 0 auto; }
.msg-orb { width: 32px; height: 32px; }
.msg-orb::before { inset: -3px; } .msg-orb::after { display: none; }
.user-avatar { width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center; font-size: 12px; font-weight: 700; color: #04121a; background: var(--grad); }
.msg-main { max-width: 80%; min-width: 0; }
.msg.user .msg-main { display: flex; flex-direction: column; align-items: flex-end; }
.msg-meta { display: flex; align-items: center; gap: 7px; margin-bottom: 7px; flex-wrap: wrap; }
.msg.user .msg-meta { flex-direction: row-reverse; }
.msg-who { font-size: 11px; color: var(--text-2); font-weight: 550; }
.msg-meta .chip { padding: 1px 7px; font-size: 9px; }
.msg-bubble { position: relative; padding: 13px 16px; border-radius: 4px 14px 14px 14px; background: rgba(22, 36, 60, 0.55); border: 1px solid var(--line); }
.msg-bubble.user {
  border-radius: 14px 4px 14px 14px;
  background: linear-gradient(135deg, rgba(34,211,238,0.16), rgba(139,92,246,0.16));
  border-color: rgba(34,211,238,0.22);
}
.msg-bubble .rich { font-size: 12.8px; }
.caret { display: inline-block; width: 6px; height: 13px; background: var(--cyan); margin-left: 2px; vertical-align: -1px; animation: blink 0.9s steps(1) infinite; }
@keyframes blink { 50% { opacity: 0; } }
.msg-cites { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
.mc-item { display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 7px; border: 1px solid var(--line); background: rgba(255,255,255,0.02); cursor: pointer; font-size: 9.5px; color: var(--text-3); }
.mc-item:hover { border-color: rgba(34,211,238,0.35); color: var(--text-2); }
.mc-idx { color: #8ef2ff; }
.mc-page { color: var(--cyan); }
.followups { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 10px; }
.followup { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; border-radius: 20px; border: 1px dashed var(--line); background: transparent; color: var(--text-3); font-size: 9.5px; cursor: pointer; }
.followup:hover { color: var(--cyan); border-color: rgba(34,211,238,0.4); }
.suggest-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 6px 0 14px 43px; }
.suggest-card { display: flex; align-items: center; gap: 8px; padding: 11px 12px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.02); color: var(--text-2); font-size: 10.5px; cursor: pointer; text-align: left; }
.suggest-card svg:first-child { color: var(--cyan); flex: 0 0 auto; }
.suggest-card svg:last-child { margin-left: auto; flex: 0 0 auto; color: var(--text-3); }
.suggest-card:hover { border-color: rgba(34,211,238,0.3); background: rgba(34,211,238,0.05); }

.composer { border-top: 1px solid var(--line); padding: 12px 16px 14px; background: rgba(8, 14, 26, 0.55); }
.composer-bar { display: flex; align-items: center; gap: 10px; margin-top: 9px; }
.socratic-toggle {
  display: inline-flex; align-items: center; gap: 5px; height: 24px; padding: 0 9px;
  border-radius: 20px; border: 1px solid var(--line); color: var(--text-3); font-size: 10px; cursor: pointer;
}
.socratic-toggle.on { color: #cabffd; border-color: rgba(139,92,246,0.4); background: rgba(139,92,246,0.12); }
.toggle-dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.send-btn { height: 30px; font-size: 11.5px; padding: 0 15px; }
.spin { animation: spinSlow 1.4s linear infinite; }

.right-col { display: flex; flex-direction: column; gap: 16px; }
.ctx-card, .state-card, .cost-card { padding: 15px; }
.pipe { display: flex; flex-direction: column; gap: 10px; }
.ps-top { display: flex; justify-content: space-between; font-size: 10px; color: var(--text-3); margin-bottom: 4px; }
.ps-bar { height: 4px; border-radius: 4px; background: rgba(255,255,255,0.06); overflow: hidden; }
.ps-bar i { display: block; height: 100%; background: var(--grad); }
.ctx-sub { font-size: 10.5px; color: var(--text-2); margin-bottom: 8px; }
.ctx-list { display: flex; flex-direction: column; gap: 4px; }
.ctx-item { display: flex; align-items: center; gap: 7px; padding: 6px; border-radius: 8px; cursor: pointer; }
.ctx-item:hover { background: rgba(34,211,238,0.05); }
.ctx-idx { width: 16px; height: 16px; border-radius: 4px; display: grid; place-items: center; font-size: 8.5px; color: #8ef2ff; background: rgba(34,211,238,0.12); }
.ctx-title { font-size: 10px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 190px; }
.ctx-meta { font-size: 8.5px; color: var(--text-3); margin-top: 2px; }
.verify-row { display: flex; align-items: center; gap: 5px; font-size: 9px; color: var(--mint); margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--line); }
.state-item { margin-bottom: 11px; }
.si-top { display: flex; justify-content: space-between; font-size: 10px; color: var(--text-2); margin-bottom: 5px; }
.state-item .bar { height: 4px; }
.state-note { font-size: 9px; color: var(--text-3); line-height: 1.7; margin-top: 10px; padding-top: 9px; border-top: 1px dashed var(--line); }
.cost-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.cost-grid > div { text-align: center; padding: 8px 3px; border-radius: 9px; background: rgba(255,255,255,0.03); }
.cg-v { display: block; font-size: 15px; color: var(--text); }
.cg-l { display: block; font-size: 8.5px; color: var(--text-3); margin-top: 2px; }
</style>
