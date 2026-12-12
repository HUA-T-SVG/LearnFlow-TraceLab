<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Bell, Search, Flame, Cpu, Cloud, Settings2, Layers, CalendarClock,
  TriangleAlert, ChevronRight, Database, Download, RotateCcw, Sparkles, LogOut
} from 'lucide-vue-next'
import { flatNav } from '@/data/nav'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import { countdownText } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const auth = useAuthStore()

const searchOpen = ref(false)
const settingsOpen = ref(false)
const q = ref('')
const inputRef = ref<any>(null)

const title = computed(() => (route.meta.title as string) || '学习驾驶舱')
const eyebrow = computed(() => (route.meta.eyebrow as string) || 'LEARNING COCKPIT')
const engineLabel = computed(() => store.db.settings.engine === 'cloud' ? '云端大模型' : '本地引擎 · 在线')

const navResults = computed(() => {
  const key = q.value.trim()
  if (!key) return flatNav.slice(0, 5)
  return flatNav.filter(i => i.label.includes(key) || i.desc.includes(key))
})
const kpResults = computed(() => {
  const key = q.value.trim()
  const list = [...store.leaves].sort((a, b) => a.mastery - b.mastery)
  if (!key) return list.slice(0, 5)
  return list.filter(k => k.name.includes(key) || k.summary.includes(key) || k.chapter.includes(key)).slice(0, 8)
})

const notifications = computed(() => {
  const items: Array<{ icon: any; title: string; desc: string; path: string; tone: string }> = []
  if (store.dueCount > 0) {
    items.push({ icon: Layers, title: `${store.dueCount} 张闪卡已到期`, desc: '先复习再精读，记忆留存率更高', path: '/memory', tone: 'amber' })
  }
  const undone = store.todayTasks.filter(t => t.status === 0).length
  if (undone > 0) {
    items.push({ icon: CalendarClock, title: `今日还有 ${undone} 个任务`, desc: '预计 65 分钟可完成闭环', path: '/plan', tone: 'cyan' })
  }
  const weak = store.weakKps[0]
  if (weak) {
    items.push({ icon: TriangleAlert, title: `薄弱点：${weak.name}`, desc: `掌握度 ${(weak.mastery * 100).toFixed(0)}%，建议优先攻克`, path: '/quiz', tone: 'rose' })
  }
  return items
})

function openSearch() {
  searchOpen.value = true
  nextTick(() => inputRef.value?.focus?.())
}
function go(path: string) {
  searchOpen.value = false
  router.push(path)
}
function goKp(id: string) {
  searchOpen.value = false
  router.push({ path: '/graph', query: { kp: id } })
}
function saveSettings() {
  settingsOpen.value = false
  ElMessage.success('配置已应用，学习状态将持续同步')
}
async function resetDemo() {
  try {
    await ElMessageBox.confirm('将清空本地学习进度并恢复演示数据，是否继续？', '重置演示数据', {
      confirmButtonText: '重置', cancelButtonText: '取消', type: 'warning'
    })
    store.resetDemo()
    ElMessage.success('演示数据已恢复')
    setTimeout(() => location.reload(), 500)
  } catch { /* cancelled */ }
}
function exportData() {
  const blob = new Blob([JSON.stringify(store.db, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `learnflow-data-${store.today}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('学习数据已导出')
}
async function logout() {
  try {
    await ElMessageBox.confirm('退出后学习进度仍保存在本机，下次登录可继续。', '退出登录', {
      confirmButtonText: '退出', cancelButtonText: '取消', type: 'warning'
    })
  } catch { return }
  auth.logout()
  router.push('/login')
}
function onKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    openSearch()
  }
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <header class="topbar">
    <div class="topbar-title">
      <div class="crumb">{{ eyebrow }}</div>
      <div class="pt">{{ title }}</div>
    </div>

    <div class="topbar-right">
      <div class="search-pill" @click="openSearch">
        <Search :size="15" />
        <span>搜索知识点、资料或功能</span>
        <span class="kbd">Ctrl K</span>
      </div>

      <el-popover placement="bottom-end" :width="340" trigger="click" popper-class="notify-pop">
        <template #reference>
          <button class="icon-btn notify-btn">
            <Bell :size="17" />
            <i v-if="notifications.length" class="notify-dot" />
          </button>
        </template>
        <div class="notify-head">
          <span>通知与提醒</span>
          <span class="chip cyan">{{ notifications.length }}</span>
        </div>
        <div v-for="n in notifications" :key="n.title" class="notify-item" @click="go(n.path)">
          <div class="ni-icon" :class="n.tone"><component :is="n.icon" :size="15" /></div>
          <div class="ni-body">
            <div class="ni-title">{{ n.title }}</div>
            <div class="ni-desc">{{ n.desc }}</div>
          </div>
          <ChevronRight :size="14" class="dim" />
        </div>
      </el-popover>

      <div class="status-chip" @click="settingsOpen = true">
        <span class="status-dot" />
        <component :is="store.db.settings.engine === 'cloud' ? Cloud : Cpu" :size="14" />
        {{ engineLabel }}
      </div>

      <div class="status-chip streak">
        <Flame :size="14" />
        <span class="mono">{{ store.db.profile.streak }}</span>
        <span>天</span>
      </div>

      <button class="icon-btn logout-top" title="退出登录" @click="logout">
        <LogOut :size="16" />
      </button>

      <div class="avatar top-avatar" @click="settingsOpen = true">{{ store.db.profile.avatar }}</div>
    </div>

    <el-dialog v-model="searchOpen" width="620px" :show-close="false" class="command-dialog" append-to-body>
      <div class="cmd-input-wrap">
        <Search :size="18" />
        <input ref="inputRef" v-model="q" class="cmd-input" placeholder="输入知识点、页码或功能名称…" />
        <span class="kbd">ESC</span>
      </div>
      <div class="cmd-body">
        <div class="cmd-group">功能导航</div>
        <div v-for="item in navResults" :key="item.path" class="cmd-item" @click="go(item.path)">
          <div class="ci-icon"><component :is="item.icon" :size="16" /></div>
          <div class="ci-body">
            <div class="ci-title">{{ item.label }}</div>
            <div class="ci-desc">{{ item.desc }}</div>
          </div>
          <ChevronRight :size="14" class="dim" />
        </div>
        <div class="cmd-group">知识点 · 按掌握度排序</div>
        <div v-for="k in kpResults" :key="k.id" class="cmd-item" @click="goKp(k.id)">
          <div class="ci-icon kp"><Sparkles :size="15" /></div>
          <div class="ci-body">
            <div class="ci-title">{{ k.name }} <span class="chip" style="margin-left: 6px">{{ k.chapter }}</span></div>
            <div class="ci-desc">掌握度 {{ (k.mastery * 100).toFixed(0) }}% · 重要度 {{ (k.importance * 100).toFixed(0) }}%</div>
          </div>
          <ChevronRight :size="14" class="dim" />
        </div>
        <div v-if="!navResults.length && !kpResults.length" class="empty-hint">没有匹配项，试试「最短路径」或「记忆」</div>
      </div>
    </el-dialog>

    <el-drawer v-model="settingsOpen" title="系统设置" size="460px">
      <div class="settings-body">
        <div class="set-block">
          <div class="set-title"><Cpu :size="15" /> 推理引擎</div>
          <div class="set-desc">默认使用离线可用的本地学习小模型；配置 OpenAI 兼容接口后可切换云端大模型。</div>
          <el-radio-group v-model="store.db.settings.engine" size="small" style="margin-top: 12px">
            <el-radio-button label="local">本地学习引擎</el-radio-button>
            <el-radio-button label="cloud">云端大模型</el-radio-button>
          </el-radio-group>
          <div class="engine-note">
            <span class="status-dot" />
            {{ store.db.settings.engine === 'local'
              ? '离线模式 · 引用检索与讲解均在本地完成，演示无需网络'
              : '云端模式 · 失败时自动降级到本地引擎，不中断学习' }}
          </div>
        </div>

        <div class="set-block">
          <div class="set-title"><Cloud :size="15" /> 模型接口</div>
          <el-input v-model="store.db.settings.apiBase" placeholder="Base URL" style="margin-bottom: 9px" :disabled="store.db.settings.engine === 'local'" />
          <el-input v-model="store.db.settings.apiKey" placeholder="API Key（仅保存在本地）" type="password" show-password style="margin-bottom: 9px" :disabled="store.db.settings.engine === 'local'" />
          <el-input v-model="store.db.settings.model" placeholder="模型标识" :disabled="store.db.settings.engine === 'local'" />
        </div>

        <div class="set-block">
          <div class="set-title"><Database :size="15" /> 调用计量</div>
          <div class="usage-grid">
            <div><span class="uv">{{ store.db.usage.calls }}</span><span class="ul">调用次数</span></div>
            <div><span class="uv">¥{{ store.db.usage.costYuan.toFixed(2) }}</span><span class="ul">累计成本</span></div>
            <div><span class="uv">{{ (store.db.usage.cacheHitRate * 100).toFixed(0) }}%</span><span class="ul">缓存命中</span></div>
          </div>
          <div class="cost-bar"><i :style="{ width: `${Math.min(100, store.db.usage.costYuan / 0.3 * 100)}%` }" /></div>
          <div class="tiny dim" style="margin-top: 6px">单用户日均成本目标 ≤ ¥0.30</div>
        </div>

        <div class="set-block">
          <div class="set-title"><Sparkles :size="15" /> 学习偏好</div>
          <div class="pref-row"><span>AI 提示音</span><el-switch v-model="store.db.settings.sound" /></div>
          <div class="pref-row"><span>目标考试</span><span class="tiny muted">{{ store.db.profile.target }}</span></div>
          <div class="pref-row"><span>考试倒计时</span><span class="tiny muted">{{ countdownText(store.db.profile.examDate) }}</span></div>
        </div>

        <div class="set-block">
          <div class="set-title"><Settings2 :size="15" /> 数据管理</div>
          <div class="toolbar" style="margin-top: 10px">
            <button class="btn-ghost" @click="exportData"><Download :size="14" /> 导出数据</button>
            <button class="btn-ghost" @click="resetDemo"><RotateCcw :size="14" /> 重置演示</button>
          </div>
          <div class="tiny dim" style="margin-top: 12px">知序 LearnFlow · v1.0 · Trae AI 原生开发</div>
        </div>

        <button class="btn-primary" style="width: 100%; justify-content: center" @click="saveSettings">保存并应用</button>
      </div>
    </el-drawer>
  </header>
</template>

<style scoped>
.notify-btn { position: relative; }
.notify-dot {
  position: absolute; top: 8px; right: 9px; width: 6px; height: 6px; border-radius: 50%;
  background: var(--rose); box-shadow: 0 0 8px var(--rose);
}
.streak { color: #ffc4a3; }
.top-avatar { cursor: pointer; width: 38px; height: 38px; border-radius: 11px; }
.logout-top:hover { color: #ffb8c4; border-color: rgba(251, 113, 133, 0.32); background: rgba(251, 113, 133, 0.07); }
@media (max-width: 1100px) {
  .search-pill { min-width: 40px; width: 40px; padding: 0; justify-content: center; }
  .search-pill span { display: none; }
  .streak { display: none; }
}
@media (max-width: 760px) {
  /* 手机宽度下顶栏只保留标题与账号操作，避免采集页被顶栏撑出横向滚动 */
  .topbar { padding: 0 14px; gap: 10px; }
  .search-pill, .status-chip { display: none; }
}
</style>

<style>
.notify-pop.el-popover.el-popper {
  background: #0b1526 !important; border: 1px solid var(--line) !important;
  border-radius: 16px !important; padding: 12px !important;
}
.notify-head {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 13px; font-weight: 600; padding: 2px 4px 10px;
}
.notify-item {
  display: flex; align-items: center; gap: 10px; padding: 10px 8px; border-radius: 11px; cursor: pointer;
}
.notify-item:hover { background: rgba(255, 255, 255, 0.04); }
.ni-icon {
  width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center; flex: 0 0 auto;
  background: var(--cyan-soft); color: var(--cyan);
}
.ni-icon.amber { background: var(--amber-soft); color: var(--amber); }
.ni-icon.rose { background: var(--rose-soft); color: var(--rose); }
.ni-title { font-size: 12.5px; color: var(--text); }
.ni-desc { font-size: 11px; color: var(--text-3); margin-top: 2px; }

.command-dialog .el-dialog__body { padding: 0 0 8px; }
.cmd-input-wrap {
  display: flex; align-items: center; gap: 10px; padding: 16px 20px;
  border-bottom: 1px solid var(--line); color: var(--text-3);
}
.cmd-input {
  flex: 1; background: transparent; border: none; outline: none; color: var(--text);
  font-size: 15px; font-family: var(--font-sans);
}
.cmd-body { max-height: 440px; overflow-y: auto; padding: 8px 10px; }
.cmd-group { font-size: 10px; letter-spacing: 0.16em; color: var(--text-3); padding: 12px 10px 6px; text-transform: uppercase; }
.cmd-item { display: flex; align-items: center; gap: 11px; padding: 9px 10px; border-radius: 11px; cursor: pointer; }
.cmd-item:hover { background: rgba(34, 211, 238, 0.07); }
.ci-icon { width: 32px; height: 32px; border-radius: 9px; display: grid; place-items: center; background: rgba(139, 92, 246, 0.12); color: #c4b5fd; }
.ci-icon.kp { background: rgba(34, 211, 238, 0.1); color: var(--cyan); }
.ci-title { font-size: 13px; color: var(--text); }
.ci-desc { font-size: 11px; color: var(--text-3); margin-top: 2px; }

.settings-body { display: flex; flex-direction: column; gap: 18px; }
.set-block {
  padding: 16px; border-radius: 15px; border: 1px solid var(--line);
  background: rgba(18, 30, 52, 0.35);
}
.set-title { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--text); }
.set-desc { font-size: 11.5px; color: var(--text-3); margin-top: 7px; line-height: 1.7; }
.engine-note { display: flex; align-items: center; gap: 7px; font-size: 11px; color: var(--text-2); margin-top: 12px; }
.usage-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }
.usage-grid > div { text-align: center; padding: 8px 4px; border-radius: 10px; background: rgba(255, 255, 255, 0.03); }
.uv { display: block; font-family: var(--font-mono); font-size: 17px; color: var(--text); }
.ul { display: block; font-size: 10px; color: var(--text-3); margin-top: 3px; }
.cost-bar { height: 4px; border-radius: 4px; background: rgba(255, 255, 255, 0.07); margin-top: 12px; overflow: hidden; }
.cost-bar i { display: block; height: 100%; background: linear-gradient(90deg, #22d3ee, #a855f7); }
.pref-row { display: flex; align-items: center; justify-content: space-between; padding: 9px 0; font-size: 12.5px; color: var(--text-2); border-bottom: 1px dashed rgba(255,255,255,0.05); }
.pref-row:last-child { border-bottom: none; }
</style>
