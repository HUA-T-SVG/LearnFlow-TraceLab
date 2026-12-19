<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Activity, ArrowRight, BookOpen, ChartNoAxesCombined, Check, CircleAlert, CodeXml, FileText, FlaskConical, Image, Link2, Radio, RefreshCw, Search, Unlink } from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import SendToDevice from '@/components/SendToDevice.vue'
import { useAuthStore } from '@/stores/auth'
import { useProjectRoom, devices } from '@/api/projectRoom'
import { type EvidenceMark, assetUrl, tracelabApi as api, TRACELAB_BASE, TraceLabError,
  type LabSnapshot, type LabEvent, type TraceLabProject, type TraceLabAsset } from '@/api/tracelab'
import RunComparison from '@/components/RunComparison.vue'
import ReportPreview from '@/components/ReportPreview.vue'
import EvidenceMedia from '@/components/EvidenceMedia.vue'
import BoardReading from '@/components/BoardReading.vue'
import AudioReading from '@/components/AudioReading.vue'

const route = useRoute()
const router = useRouter()
const key = 'tracelab.selected.' + JSON.stringify([TRACELAB_BASE, useAuthStore().user?.username || ''])
const projects = ref<TraceLabProject[]>([])
const project = ref('')
const view = shallowRef<LabSnapshot>()
const selected = ref('')
const preview = ref('')
const focused = ref('')
const search = ref('')
const filter = ref('all')
const loading = ref(true)
const failure = ref('')
const writing = ref(false)
const report = ref('')
const level = ref(1)
const detail = ref<HTMLElement>()
const media = ref<InstanceType<typeof EvidenceMedia>>()
const position = ref(-1)
const playing = ref(false)
watch([selected,preview], () => { position.value=-1; playing.value=false })
function onPlayback(ms:number, active:boolean) { position.value=ms; playing.value=active }
let pendingCheck = 0
let revision = 0
let listRevision = 0
let disposed = false
let timer = 0
let incoming = ''
const filters = {all:'全部', trace:'报错', run:'实验', asset:'素材'}
const icons = {trace:CircleAlert, run:FlaskConical, asset:Image}
const assetTypes: Record<string, string> = {blackboard_photo:'课堂板书', audio_clip:'课堂录音', handwriting:'手写推演', slide_page:'课件'}
const nameOf = (a: TraceLabAsset) => assetTypes[a.asset_type] || a.asset_type
const time = (s: string) => s.slice(5,16).replace('T',' ')
const title = (e: LabEvent) => e.kind === 'trace' ? e.data.error_type : e.kind === 'run' ? e.data.run_name : nameOf(e.data)
const caption = (e: LabEvent) => e.kind === 'trace' ? e.data.error_message || e.id :
  e.kind === 'run' ? e.data.hypothesis_note || JSON.stringify(e.data.metrics) :
  e.data.corrected_content || e.data.recognition?.review_text || e.data.raw_content || e.id
const events = computed(() => view.value?.events || [])
const assets = computed(() => events.value.flatMap(e => e.kind === 'asset' ? [e.data] : []))
watch(() => assets.value.some(a => a.recognition?.state === 'running' || a.transcription?.state === 'running'), pending => {
  window.clearInterval(pendingCheck)
  if (pending) pendingCheck = window.setInterval(schedule, 5000)
})
const runs = computed(() => events.value.flatMap(e => e.kind === 'run' ? [e.data] : []))
const current = computed(() => events.value.find(e => e.id === selected.value))
const trace = computed(() => current.value?.kind === 'trace' ? current.value.data : undefined)
const links = computed(() => trace.value?.evidence_ids || (current.value?.kind === 'run' ? current.value.data.linked_asset_ids : []))
const evidence = computed(() => assets.value.find(a => a.asset_id === preview.value))
const linked = computed(() => links.value.includes(preview.value))
const related = computed(() => events.value.filter(e => e.kind === 'trace' ? e.data.evidence_ids.includes(selected.value) :
  e.kind === 'run' && e.data.linked_asset_ids.includes(selected.value)))
const visible = computed(() => events.value.filter(e => (filter.value === 'all' || filter.value === e.kind)
  && [title(e), caption(e), e.id].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())))
const lines = computed(() => trace.value?.code_snippet.split('\n').map(line => {
  const match = line.match(/^\s*(?:>>)?\s*(\d+): ?(.*)$/)
  return {number:match?.[1], text:match?.[2] ?? line, hit:/^\s*>>|<--\s*Error/.test(line)}
}) || [])
const hints = computed(() => {
  const t = trace.value
  const target = lines.value.find(l => l.hit)?.number
  return [
    ['思路点拨', t?.hint_l1 || '先用一句话描述这一步的预期输出，再对照错误消息，找出与预期不符的输入。'],
    ['错误定位', t?.hint_l2 || (target ? '从第 ' + target + ' 行开始，' : '在报错语句前，') + '逐项核对参与运算的变量形状、类型与取值范围。'],
    ['局部验证', t?.hint_l3 || '单独运行出错的表达式。每次只调整一个输入，记录结果，再回到完整实验验证。']
  ]
})
const {device, peers, status, connected, connect, handoff} = useProjectRoom(project, schedule, schedule,
  (id, sender) => { incoming = id; ElMessage.info(devices[sender] + '发来了接续请求'); schedule() },
  removed)

function removed() {
  ElMessage.warning('项目已删除，正在刷新列表')
  projects.value = projects.value.filter(p => p.id !== project.value)
  project.value = ''
  void loadList()
}
function choose(id: string, jump = false) {
  const item = events.value.find(e => e.id === id)
  if (!item) return
  if (jump) { filter.value = 'all'; search.value = '' }
  selected.value = id
  level.value = 1
  preview.value = item.kind === 'asset' ? id : links.value[0] || assets.value[0]?.asset_id || ''
  if (jump || innerWidth <= 860) void nextTick(() => {
    document.getElementById('event-' + id)?.scrollIntoView({block:'nearest'})
    detail.value?.scrollIntoView({block:'nearest',behavior:'smooth'})
  })
}
function schedule() {
  if (timer || disposed) return
  timer = window.setTimeout(() => { timer = 0; void refresh() }, 120)
}
async function refresh() {
  const id = project.value
  if (!id || disposed) return
  const token = ++revision
  try {
    const fresh = await api.workbench(id)
    if (token !== revision || disposed) return
    view.value = fresh
    failure.value = ''
    if (incoming) {
      const target = incoming
      incoming = ''
      if (events.value.some(e => e.id === target)) { choose(target, true); focused.value = target }
      else ElMessage.warning('该记录已不存在')
    }
    if (!current.value && events.value.length) {
      const first = events.value.find(e => e.kind === 'trace' && !e.data.is_resolved) || events.value[0]
      choose(first.id)
    }
    if (!evidence.value && assets.value.length) preview.value = links.value[0] || assets.value[0].asset_id
  } catch (e) {
    if (token !== revision || disposed) return
    if (e instanceof TraceLabError && e.code === 40401) removed()
    else failure.value = (e as Error).message
  } finally { if (token === revision) loading.value = false }
}
async function loadList() {
  const token = ++listRevision
  loading.value = true
  try {
    const all: TraceLabProject[] = []
    for (;;) {
      const page = await api.listProjects(all.length)
      all.push(...page.projects)
      if (!page.projects.length || all.length >= page.total) break
    }
    if (disposed || token !== listRevision) return
    projects.value = all
    let saved = ''
    try { saved = localStorage.getItem(key) || '' } catch { /* session only */ }
    const preferred = route.query.project || project.value || saved
    const id = all.find(p => p.id === preferred)?.id || all[0]?.id || ''
    failure.value = ''
    if (id !== project.value) project.value = id
    else {
      syncQuery(id)
      if (id) { if (!connected.value) connect(); await refresh() }
    }
    if (!id) loading.value = false
  } catch (e) {
    if (token === listRevision) { failure.value = (e as Error).message; loading.value = false }
  }
}
function syncQuery(id: string) {
  if (disposed || route.name !== 'workbench' || route.query.project === (id || undefined)) return
  void router.replace({path:route.path, query:{...route.query, project:id || undefined}})
}
watch(() => route.query.project, target => {
  if (route.name !== 'workbench' || target === project.value) return
  if (typeof target === 'string' && projects.value.some(p => p.id === target)) {
    project.value = target
  } else if (target != null) {
    // 外部链接可能指向另一台设备刚创建的项目。先清掉旧详情，再重新取列表。
    project.value = ''
    void loadList()
  } else if (project.value) syncQuery(project.value)
})
watch(project, id => {
  revision++
  view.value = undefined
  incoming = selected.value = preview.value = search.value = report.value = focused.value = ''
  filter.value = 'all'
  if (!id) return
  loading.value = true
  try { localStorage.setItem(key, id) } catch { /* storage disabled */ }
  syncQuery(id)
  void refresh()
}, {flush:'sync'})
async function action(kind: 'export' | 'resolve' | 'link', mark?:EvidenceMark) {
  if (writing.value || !view.value) return
  const id = project.value
  writing.value = true
  try {
    if (kind === 'export') {
      const data = await api.report(id)
      if (project.value === id && !disposed) report.value = data.markdown
      return
    }
    if (kind === 'resolve') await api.resolve(selected.value,id)
    else await api.evidence(id, selected.value, preview.value, !!mark || !linked.value, mark)
    if (project.value === id && !disposed) await refresh()
  } catch (e) { if (!disposed && id === project.value) ElMessage.error((e as Error).message) }
  finally { writing.value = false }
}
onMounted(() => { void loadList(); window.addEventListener('online',loadList) })
onUnmounted(() => { disposed = true; clearTimeout(timer); clearInterval(pendingCheck); window.removeEventListener('online',loadList) })
</script>

<template>
  <div class="bench">
    <PageHeader eyebrow="TRACELAB  /  WORKBENCH" title="实验工作台">
      <template #actions>
        <RouterLink class="btn-ghost" to="/capture"><BookOpen :size="15"/> 实验采集</RouterLink>
        <button class="btn-primary" :disabled="!view || writing" @click="action('export')"><FileText :size="15"/> 导出报告</button>
      </template>
    </PageHeader>
    <section class="glass toolbar">
      <el-select v-model="project" aria-label="实验项目" filterable fit-input-width placeholder="选择项目"
        :title="view?.project.title" :disabled="writing">
        <el-option v-for="p in projects" :key="p.id" :label="p.title" :title="p.title" :value="p.id"/>
      </el-select>
      <span v-if="view" class="course">{{ view.project.course_name }} · {{ project }}</span>
      <div class="row sync">
        <span :class="{good: connected}"><Radio :size="15"/> {{ status }}</span>
        <select v-model="device" aria-label="本机设备">
          <option v-for="(label,k) in devices" :key="k" :value="k">{{ label }}</option>
        </select>
        <button class="icon-btn" aria-label="刷新项目" :disabled="loading" @click="loadList"><RefreshCw :size="15"/></button>
      </div>
    </section>
    <div v-if="failure" class="banner" role="alert">{{ failure }} <button @click="loadList">重新加载</button></div>
    <div v-if="!view && loading" class="blank">正在读取实验记录…</div>
    <div v-else-if="!failure && !events.length" class="glass blank">
      <FlaskConical :size="36"/><h2>{{ project ? '还没有实验记录' : '创建你的第一个项目' }}</h2>
      <p>{{ project ? '在采集页上传板书或录音，或使用 SDK 上报一次实验。' : '在实验采集页创建项目后，即可追踪报错和调参过程。' }}</p>
      <RouterLink class="btn-primary" to="/capture">前往实验采集 <ArrowRight :size="15"/></RouterLink>
    </div>
    <template v-if="view && events.length">
      <div class="board glass">
        <aside class="timeline">
          <h2><Activity/> 实验时间线 <small>{{ visible.length }} 条</small></h2>
          <label class="find"><Search :size="15"/><input v-model="search" aria-label="搜索记录" placeholder="搜索名称、消息或 ID"/></label>
          <div class="filters">
            <button v-for="(label,k) in filters" :key="k" :aria-pressed="filter===k" @click="filter=k">{{ label }}</button>
          </div>
          <div class="entries">
            <p v-if="!visible.length" class="muted">没有匹配的记录</p>
            <button v-for="e in visible" :id="'event-'+e.id" :key="e.id" :class="['entry',e.kind]" :aria-pressed="selected===e.id"
              @click="focused='';choose(e.id)">
              <div class="row"><component :is="icons[e.kind]" :size="14"/>{{ time(e.at) }}
                <span v-if="e.kind==='trace'" :class="{good:e.data.is_resolved}">{{ e.data.is_resolved?'已修复':'待排查' }}</span>
                <span v-else>{{ filters[e.kind] }}</span>
              </div>
              <b>{{ title(e) }}</b><div class="clip">{{ caption(e) }}</div>
            </button>
          </div>
        </aside>
        <section v-if="current" ref="detail" class="detail">
          <div v-if="focused===selected" class="good">已定位到其他设备发来的记录</div>
          <template v-if="trace">
            <h2><CodeXml/> 报错现场 <small>{{ selected }}</small></h2>
            <div class="problem">
              <b>{{ trace.error_type }}</b>
              <p>{{ trace.error_message || '未附带错误消息' }}</p>
            </div>
            <div v-if="trace.code_snippet" class="source">
              <header>Python <small>{{ time(trace.created_at) }}</small></header>
              <pre><code v-for="(l,i) in lines" :key="i" :class="{hit:l.hit}"><span>{{ l.number || '·' }}</span>{{ l.text || ' ' }}</code></pre>
            </div>
            <div v-if="trace.tensor_summary && typeof trace.tensor_summary==='object'" class="variables">
              <div v-for="(v,k) in trace.tensor_summary" :key="k"><b>{{ k }}</b> {{ v }}</div>
            </div>
            <div class="row resolution">
              <span v-if="trace.is_resolved" class="good"><Check :size="16"/> 已独立修复</span>
              <button v-else class="btn-ghost" :disabled="writing" @click="action('resolve')"><Check :size="15"/> 标记为已修复</button>
              <SendToDevice :device="device" :peers="peers" @send="handoff($event,'trace',selected)"/>
            </div>
            <h2><BookOpen/> 排查引导 <small>{{ trace.matched_concept || '自查步骤' }}</small></h2>
            <div v-for="(step,i) in hints" :key="i" class="step">
              <button :disabled="level<i" :aria-expanded="level>=i+1" @click="level=Math.max(level,i+1)">
                <b>L{{ i+1 }}</b>{{ step[0] }}<small>{{ level<i ? '先查看 L'+i : level<i+1 ? '展开' : '已展开' }}</small>
              </button>
              <p v-if="level>=i+1">{{ step[1] }}</p>
            </div>
          </template>
          <template v-else-if="current.kind==='run'">
            <h2><ChartNoAxesCombined/> 调参对比 <small>{{ selected }}</small></h2>
            <RunComparison :key="selected" :run="current.data" :runs="runs"/>
          </template>
          <template v-else-if="current.kind==='asset'">
            <h2><Link2/> 素材溯源 <small>{{ selected }}</small></h2>
            <h3>{{ title(current) }}</h3>
            <p class="muted">{{ time(current.at) }} · {{ devices[current.data.device_source as keyof typeof devices] }}</p>
            <BoardReading v-if="current.data.recognition" :key="current.id" :asset="current.data"
              :info="current.data.recognition" @changed="schedule" @locate="media?.showRegion($event)"/>
            <AudioReading v-else-if="current.data.transcription" :key="current.id" :asset="current.data"
              :info="current.data.transcription" :position="position" :playing="playing"
              @changed="schedule" @play="media?.playAt($event)" @pause="media?.pause()"/>
            <p v-else>{{ current.data.corrected_content || current.data.raw_content }}</p>
            <h3>引用这份素材的记录 · {{ related.length }}</h3>
            <p v-if="!related.length" class="muted">选择一条报错或实验，再将这份素材关联为依据。</p>
            <button v-for="item in related" :key="item.id" class="entry" @click="choose(item.id,true)">
              <b>{{ title(item) }} ↗</b>{{ time(item.at) }} · {{ item.id }}
            </button>
          </template>
        </section>
        <aside class="evidence">
          <h2><Link2/> 原始依据 <small>{{ current?.kind==='asset' ? '素材浏览' : '已关联 '+links.length+' 份' }}</small></h2>
          <template v-if="evidence">
            <div class="row label"><b>{{ nameOf(evidence) }}</b><small>{{ time(evidence.created_at) }}</small></div>
            <EvidenceMedia ref="media" :key="selected+preview" :asset="evidence" :mark="current?.positions?.[preview]"
              :editable="current?.kind!=='asset' && !writing" @save="action('link',$event)" @playback="onPlayback"/>
            <div class="row meta"><span>{{ preview }}</span><span>{{ devices[evidence.device_source as keyof typeof devices] }}</span></div>
            <button v-if="current?.kind!=='asset' && evidence.recognition" class="btn-ghost" @click="choose(preview,true)">查看板书识别</button>
            <button v-else-if="current?.kind!=='asset' && evidence.transcription" class="btn-ghost" @click="choose(preview,true)">查看录音转写</button>
            <p v-else-if="!evidence.recognition && !evidence.transcription && (evidence.corrected_content || evidence.raw_content)">{{ evidence.corrected_content || evidence.raw_content }}</p>
            <button v-if="current?.kind!=='asset'" class="attach" :class="{linked}" :disabled="writing" @click="action('link')">
              <component :is="linked ? Unlink : Link2" :size="15"/>{{ linked ? '已关联 · 解除关联' : '关联为当前记录的依据' }}
            </button>
            <SendToDevice :device="device" :peers="peers" @send="handoff($event,'asset',preview)"/>
            <h3>项目素材 · {{ assets.length }}</h3>
            <div class="gallery">
              <button v-for="a in assets" :key="a.asset_id" :aria-pressed="preview===a.asset_id" @click="current?.kind==='asset' ? choose(a.asset_id) : preview=a.asset_id">
                <Activity v-if="a.asset_type==='audio_clip'" :size="21"/><img v-else :src="assetUrl(a.file_url)" loading="lazy" alt=""/>
                <span>{{ nameOf(a) }}<small>{{ a.asset_id }}</small></span>
                <Link2 v-if="links.includes(a.asset_id)" :size="14" aria-label="已关联"/>
              </button>
            </div>
          </template>
          <div v-else class="blank">还没有课堂素材<RouterLink to="/capture">去采集</RouterLink></div>
        </aside>
      </div>
      <footer class="row"><FlaskConical :size="17"/> {{ view.stats.total_runs }} 次实验 <span>·</span>
        {{ view.stats.resolved_errors }} / {{ view.stats.total_errors }} 条报错已修复 <span>·</span> {{ view.stats.total_assets }} 份素材
      </footer>
    </template>
    <ReportPreview v-if="report" :markdown="report" :project="project" @close="report=''"/>
  </div>
</template>

<style scoped>
.bench {font-size:13px;overflow-wrap:anywhere;line-height:1.6}
.row, h2, .toolbar, .find, .step button, .attach, .gallery button, .sync span, .resolution span {display:flex;align-items:center;gap:9px}
.row,.toolbar {flex-wrap:wrap}
.toolbar {padding:12px 16px;margin-bottom:16px;border-radius:15px}
.toolbar .el-select {width:min(100%,290px)}
.sync {margin-left:auto}
.course,.muted,small,.meta,footer,.sync {color:var(--text-2)}
.good,.linked {color:var(--mint)!important}
small {font-size:12px;font-weight:400}
h2 {font-size:16px;margin:0 0 18px}
h2 :deep(svg){color:var(--cyan);width:18px}
h2 small,.entry .row span,.label small,.step small {margin-left:auto}
h3 {font-size:14px;margin:20px 0 10px}
button,select,input {font:inherit}
button {cursor:pointer}
button:disabled {cursor:default;opacity:.65}
select,.find {background:var(--bg-soft);border:1px solid var(--line-strong);border-radius:9px;color:var(--text);padding:7px 10px}
.find {color:var(--text-2)}
.find input {width:100%;min-width:0;background:none;color:var(--text);border:0}
.board {display:grid;grid-template-columns:minmax(210px,22%) minmax(0,1fr) minmax(250px,28%);overflow:hidden}
.board> * {min-width:0;padding:21px}
.timeline,.evidence {background:rgba(7,14,27,.4);padding:20px 16px}
.timeline {border-right:1px solid var(--line)}
.evidence {border-left:1px solid var(--line)}
.filters {display:flex;margin:12px 0}
.filters button,.banner button {flex:1;padding:6px 0;color:var(--text-2);background:transparent;border:none;font-size:12px;border-radius:7px}
.entries,.gallery {display:grid;gap:7px;overflow:auto;max-height:580px;scrollbar-width:thin}
.entry,.gallery button,.step button {width:100%;background:none;text-align:left;color:var(--text);border:1px solid transparent;padding:11px;border-radius:11px;min-width:0}
.entry {color:var(--text-2);font-size:12px}
.entry b {display:block;color:var(--text);font-size:14px;margin:5px 0 1px}
.entry .row {gap:5px;font-family:var(--font-mono)}
.trace .row :deep(svg),.trace .row span,.problem b {color:var(--rose)}
.run .row :deep(svg) {color:var(--mint)}
.asset .row :deep(svg) {color:#b39afa}
.clip,.entry b {overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.entries {grid-template-columns:minmax(0,1fr)}
.entry:hover,.gallery button:hover,.step button:hover {background:var(--panel-strong)}
button[aria-pressed=true],.attach {color:var(--cyan);border-color:rgba(34,211,238,.38);background:rgba(34,211,238,.09)}
.problem {padding:13px 15px;background:rgba(251,113,133,.08);border-left:3px solid var(--rose);border-radius:0 10px 10px 0;margin-bottom:16px}
.problem b {font:600 16px var(--font-mono)}
.problem p,.step p {margin:6px 0 0;white-space:pre-wrap}
.source {background:#060d1b;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.source header {padding:9px 14px;color:var(--cyan);border-bottom:1px solid var(--line);display:flex;justify-content:space-between}
pre {margin:0;padding:12px 0;overflow:auto;max-height:340px}
code {display:block;font:13px/1.95 var(--font-mono);padding-right:12px;white-space:pre-wrap;overflow-wrap:anywhere}
code span {display:inline-block;min-width:42px;color:#829abe;text-align:right;margin-right:14px}
.hit {color:#ffbcab;background:#5025369e;border-left:2px solid var(--rose)}
.variables {display:flex;gap:6px;flex-wrap:wrap;margin-top:12px}
.variables div {border:1px solid var(--line);padding:5px 9px;border-radius:6px;color:var(--text-2);font:12px/1.6 var(--font-mono)}
.variables b,.step b,.banner button,.blank a:not(.btn-primary){color:var(--cyan)}
.resolution {justify-content:space-between;margin:16px 0 24px}
.step {border-top:1px solid var(--line)}
.step button {padding:12px 4px}
.step p {color:var(--text-2);padding:0 4px 14px;margin:0}
.label {margin-bottom:10px}
.meta {justify-content:space-between;font-size:12px;margin:9px 0}
.attach {width:100%;justify-content:center;border:1px solid var(--line-strong);border-radius:10px;padding:10px;margin:12px 0 4px}
.gallery {max-height:290px}
.gallery button {padding:7px;gap:10px}
.gallery img,.gallery button>:first-child {width:36px;height:36px;border-radius:6px;object-fit:cover;background:#12203b}
.gallery button>svg:first-child {padding:8px}
.gallery small {display:block;font:11px/1.5 var(--font-mono)}
.gallery span {flex:1}
footer {padding:16px 6px}
.blank {display:flex;align-items:center;justify-content:center;flex-direction:column;padding:56px 12px;gap:12px;text-align:center}
.blank h2 {margin:0}
.banner {color:var(--amber);margin-bottom:12px}
@media(max-width:1100px){.board{grid-template-columns:210px minmax(0,1fr)}.evidence{grid-column:1/-1;border-top:1px solid var(--line)}.gallery{grid-template-columns:repeat(auto-fit,minmax(172px,1fr))}}
@media(max-width:760px){.board{display:block}.board>*{padding:16px}.detail{border-top:1px solid var(--line)}.entries{max-height:225px}.sync{margin:0}.course{width:100%}.timeline{border:0}.toolbar .el-select{width:100%}}
</style>
