<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Upload, FileText, FileType2, Video, Link2, Search, Layers, Database,
  CheckCircle2, Loader, RefreshCw, Quote, BookOpen, ChevronRight, Sparkles,
  ScanText, Boxes, Trash2, ExternalLink, Cpu, FileCode2, X, Plus, CircleDot
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import { useAppStore } from '@/stores/app'
import type { Chunk, Material } from '@/types'
import { relativeTime, dateLabel, escapeHtml } from '@/utils/format'

const store = useAppStore()
const router = useRouter()

const fileInput = ref<HTMLInputElement>()
const query = ref('')
const filter = ref<'all' | 'parsed' | 'parsing'>('all')
const materialDrawer = ref(false)
const chunkDrawer = ref(false)
const activeMaterial = ref<Material | null>(null)
const activeChunk = ref<Chunk | null>(null)
const timers: number[] = []

const totalChunks = computed(() => store.db.materials.reduce((s, m) => s + m.chunkCount, 0))
const parsing = computed(() => store.db.materials.filter(m => m.parseStatus === 1))
const parsed = computed(() => store.db.materials.filter(m => m.parseStatus === 2))

const filteredMaterials = computed(() => {
  let list = store.db.materials
  if (filter.value === 'parsed') list = list.filter(m => m.parseStatus === 2)
  if (filter.value === 'parsing') list = list.filter(m => m.parseStatus !== 2)
  if (query.value.trim()) {
    const q = query.value.trim().toLowerCase()
    list = list.filter(m => m.title.toLowerCase().includes(q) || m.tags.some(t => t.includes(q)))
  }
  return list
})

const searchResults = computed(() => {
  const q = query.value.trim()
  if (!q) return [] as Array<{ chunk: Chunk; material?: Material }>
  const hits = store.db.chunks.filter(c => c.content.includes(q) || c.heading.includes(q))
  return hits.slice(0, 8).map(chunk => ({ chunk, material: store.material(chunk.materialId) }))
})

const materialChunks = computed(() => {
  if (!activeMaterial.value) return []
  return store.db.chunks.filter(c => c.materialId === activeMaterial.value!.id)
})

const typeIcon: Record<string, any> = {
  pdf: FileText, docx: FileType2, pptx: FileType2, md: FileCode2, img: BookOpen, video: Video, url: Link2
}
const typeTone: Record<string, string> = {
  pdf: 'rose', docx: 'cyan', pptx: 'amber', md: 'mint', img: 'violet', video: 'violet', url: 'cyan'
}
const stageLabel = (p: number) => {
  if (p < 22) return '版面还原'
  if (p < 45) return 'OCR 识别'
  if (p < 72) return '语义切片'
  if (p < 100) return '向量化索引'
  return '解析完成'
}

function pickFile() { fileInput.value?.click() }

function splitText(text: string) {
  const paras = text.split(/\n{2,}|\r\n\r\n/).map(p => p.trim()).filter(Boolean)
  const out: string[] = []
  let buf = ''
  for (const p of paras) {
    if ((buf + p).length > 460 && buf) { out.push(buf); buf = p }
    else buf = buf ? `${buf}\n\n${p}` : p
  }
  if (buf) out.push(buf)
  return out.slice(0, 60)
}

async function handleFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const ext = (file.name.split('.').pop() || '').toLowerCase()
  const type: Material['type'] = ['pdf', 'docx', 'pptx', 'md', 'txt', 'png', 'jpg', 'jpeg'].includes(ext)
    ? (['png', 'jpg', 'jpeg'].includes(ext) ? 'img' : (ext === 'txt' ? 'md' : ext as Material['type']))
    : 'url'
  const pages = type === 'pdf' ? 120 : type === 'md' ? 8 : 40
  const mat = store.addMaterialSimulated(file.name, type, pages)
  activeMaterial.value = mat
  input.value = ''

  let textChunks: string[] = []
  if (type === 'md' || type === 'docx') {
    try {
      const text = await file.text()
      if (text && !text.includes('\u0000')) textChunks = splitText(text)
    } catch { /* ignore */ }
  }

  let p = 6
  const timer = window.setInterval(() => {
    p += Math.round(Math.random() * 13 + 8)
    if (p >= 100) {
      p = 100
      clearInterval(timer)
      store.advanceParse(mat.id, 100)
      if (textChunks.length) {
        textChunks.forEach((content, i) => {
          store.db.chunks.push({
            id: `uc-${Date.now()}-${i}`,
            materialId: mat.id,
            page: i + 1,
            heading: `${file.name} › 第 ${i + 1} 段`,
            content,
            kpIds: []
          })
        })
        mat.chunkCount = textChunks.length
        ElMessage.success(`《${file.name}》解析完成，${textChunks.length} 个切片已进入检索与引用`)
      } else {
        ElMessage.success(`《${file.name}》解析完成，已向量化并写入索引`)
      }
    } else {
      store.advanceParse(mat.id, p)
    }
  }, 420)
  timers.push(timer)
}

function openMaterial(m: Material) {
  activeMaterial.value = m
  materialDrawer.value = true
}
function openChunk(c: Chunk) {
  activeChunk.value = c
  chunkDrawer.value = true
}
function askChunk(c: Chunk) {
  chunkDrawer.value = false
  router.push({ path: '/tutor', query: { q: c.content.slice(0, 40) } })
}
function addChunkCard(c: Chunk) {
  const kpId = c.kpIds[0]
  if (kpId) store.addCardFromKp(kpId)
  ElMessage.success('已加入记忆引擎，明日进入复习队列')
}
function snippet(text: string, key: string) {
  const idx = text.indexOf(key)
  const start = Math.max(0, idx - 36)
  const s = text.slice(start, start + 150)
  return `${start > 0 ? '…' : ''}${s}${start + 150 < text.length ? '…' : ''}`
}
function highlight(text: string, key: string) {
  if (!key) return escapeHtml(text)
  return escapeHtml(text).replace(new RegExp(key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g'), m => `<mark>${m}</mark>`)
}
function removeMaterial(m: Material) {
  const idx = store.db.materials.findIndex(x => x.id === m.id)
  if (idx >= 0) store.db.materials.splice(idx, 1)
  store.db.chunks = store.db.chunks.filter(c => c.materialId !== m.id)
  ElMessage.success('资料与切片已删除，向量索引同步清理')
}

onUnmounted(() => timers.forEach(t => clearInterval(t)))
</script>

<template>
  <div class="materials">
    <PageHeader
      eyebrow="MATERIAL HUB"
      title="资料中枢"
      desc="把 PDF、课件、真题与笔记统一收束为可检索、可引用、可计算的结构化资产。这是整个学习闭环的入口。"
    >
      <template #actions>
        <button class="btn-ghost" @click="fileInput?.click()">
          <Plus :size="14" /> 导入示例
        </button>
        <button class="btn-primary" @click="pickFile">
          <Upload :size="15" /> 上传资料
        </button>
        <input ref="fileInput" type="file" hidden accept=".pdf,.docx,.pptx,.md,.txt,.png,.jpg,.jpeg" @change="handleFile" />
      </template>
    </PageHeader>

    <div class="kpi-row">
      <div class="glass kpi reveal d1">
        <div class="kpi-icon cyan"><Database :size="18" /></div>
        <div><div class="stat-value">{{ store.db.materials.length }}</div><div class="stat-label">资料总量</div></div>
        <span class="chip mint">多格式</span>
      </div>
      <div class="glass kpi reveal d2">
        <div class="kpi-icon violet"><Layers :size="18" /></div>
        <div><div class="stat-value">{{ totalChunks }}</div><div class="stat-label">语义切片</div></div>
        <span class="chip">页偏移可溯</span>
      </div>
      <div class="glass kpi reveal d3">
        <div class="kpi-icon mint"><Boxes :size="18" /></div>
        <div><div class="stat-value">{{ totalChunks }}</div><div class="stat-label">向量索引</div></div>
        <span class="chip mint">1024 维</span>
      </div>
      <div class="glass kpi reveal d4">
        <div class="kpi-icon amber"><Loader :size="18" class="spin" /></div>
        <div><div class="stat-value">{{ parsing.length }}</div><div class="stat-label">解析队列</div></div>
        <span class="chip amber">异步</span>
      </div>
    </div>

    <div class="mat-grid">
      <div class="glass card-pad lib-card reveal d2">
        <div class="section-head">
          <div class="sh-title">资料库</div>
          <span class="chip">{{ filteredMaterials.length }} 份</span>
          <div class="sh-right">
            <div class="mini-search">
              <Search :size="13" />
              <input v-model="query" placeholder="搜索资料或切片内容…" />
              <X v-if="query" :size="12" class="clr" @click="query = ''" />
            </div>
          </div>
        </div>

        <div class="filter-tabs">
          <button :class="{ on: filter === 'all' }" @click="filter = 'all'">全部</button>
          <button :class="{ on: filter === 'parsed' }" @click="filter = 'parsed'">已解析</button>
          <button :class="{ on: filter === 'parsing' }" @click="filter = 'parsing'">解析中</button>
        </div>

        <div v-if="query && searchResults.length" class="search-results">
          <div class="sr-head"><ScanText :size="13" /> 切片命中 {{ searchResults.length }} 条 · 混合检索</div>
          <div v-for="r in searchResults" :key="r.chunk.id" class="sr-item" @click="openChunk(r.chunk)">
            <div class="sr-title">{{ r.chunk.heading }}</div>
            <div class="sr-snippet" v-html="highlight(snippet(r.chunk.content, query), query)" />
            <div class="sr-meta">
              <BookOpen :size="11" /> {{ r.material?.title }} · P{{ r.chunk.page }}
              <span class="sr-go">定位切片 <ChevronRight :size="11" /></span>
            </div>
          </div>
        </div>

        <div class="material-list">
          <div v-for="m in filteredMaterials" :key="m.id" class="material-item">
            <div class="mi-icon" :class="typeTone[m.type]">
              <component :is="typeIcon[m.type] || FileText" :size="19" />
            </div>
            <div class="mi-main">
              <div class="mi-title-row">
                <span class="mi-title">{{ m.title }}</span>
                <span v-if="m.parseStatus === 2" class="chip mint"><CheckCircle2 :size="10" /> 已解析</span>
                <span v-else class="chip amber"><Loader :size="10" class="spin" /> {{ stageLabel(m.progress) }}</span>
              </div>
              <div class="mi-meta">
                <span>{{ m.author }}</span><span class="dot">·</span>
                <span>{{ m.size }}</span><span class="dot">·</span>
                <span v-if="m.pages">{{ m.pages }} 页</span>
                <span v-if="m.chunkCount">{{ m.chunkCount }} 切片</span>
                <span class="dim">{{ relativeTime(m.uploadedAt) }}</span>
              </div>
              <div v-if="m.parseStatus !== 2" class="mi-progress">
                <div class="bar"><i :style="{ width: m.progress + '%' }" /></div>
                <span class="mono tiny">{{ m.progress }}%</span>
              </div>
              <div class="mi-tags">
                <span v-for="t in m.tags" :key="t" class="tag">{{ t }}</span>
              </div>
            </div>
            <div class="mi-actions">
              <button class="btn-ghost" style="height: 30px" @click="openMaterial(m)">
                <Layers :size="13" /> 切片
              </button>
              <button class="icon-mini" title="删除资料" @click="removeMaterial(m)"><Trash2 :size="13" /></button>
            </div>
          </div>
          <div v-if="!filteredMaterials.length" class="empty-hint">没有匹配的资料，试试上传一份 PDF 或 Markdown。</div>
        </div>
      </div>

      <div class="side-col">
        <div class="glass card-pad pipeline-card reveal d3">
          <div class="section-head">
            <div class="sh-title">解析流水线</div>
            <span class="chip cyan"><Cpu :size="11" /> 异步</span>
          </div>
          <div v-if="parsing.length" class="pipeline">
            <div class="pipe-file">{{ parsing[0].title }}</div>
            <div class="pipe-steps">
              <div
                v-for="(s, i) in ['版面还原', 'OCR 识别', '语义切片', '向量化索引']" :key="s"
                class="pipe-step" :class="{ on: parsing[0].progress >= i * 25 + 10, done: parsing[0].progress >= (i + 1) * 25 }"
              >
                <div class="ps-dot"><CheckCircle2 v-if="parsing[0].progress >= (i + 1) * 25" :size="11" /><span v-else>{{ i + 1 }}</span></div>
                <span>{{ s }}</span>
              </div>
            </div>
            <div class="bar"><i :style="{ width: parsing[0].progress + '%' }" /></div>
            <div class="pipe-foot">
              <span class="tiny dim">{{ stageLabel(parsing[0].progress) }} 中</span>
              <span class="mono tiny">{{ parsing[0].progress }}%</span>
            </div>
          </div>
          <div v-else class="pipe-idle">
            <CheckCircle2 :size="22" />
            <div>
              <div class="pi-t">所有资料均已解析</div>
              <div class="pi-d">760 个切片可检索、可引用</div>
            </div>
          </div>
          <div class="pipe-note">
            沿标题层级切片，单块约 500 字、跨块 80 字重叠，保留页码与原文偏移——这是引用溯源的数据基础。
          </div>
        </div>

        <div class="glass card-pad retrieve-card reveal d4">
          <div class="section-head">
            <div class="sh-title">检索质量</div>
            <span class="chip mint">混合召回</span>
          </div>
          <div class="rq-row">
            <div class="rq-k">向量召回</div>
            <div class="rq-bar"><i style="width: 92%" /></div>
            <span class="mono tiny">Top20</span>
          </div>
          <div class="rq-row">
            <div class="rq-k">关键词召回</div>
            <div class="rq-bar"><i style="width: 84%" /></div>
            <span class="mono tiny">Top20</span>
          </div>
          <div class="rq-row">
            <div class="rq-k">RRF 融合</div>
            <div class="rq-bar"><i style="width: 88%" /></div>
            <span class="mono tiny">Top5</span>
          </div>
          <div class="divider" style="margin: 12px 0" />
          <div class="rq-foot">
            <span><Sparkles :size="12" /> 引用合法性校验</span>
            <span class="chip mint">100% 可定位</span>
          </div>
        </div>

        <div class="glass card-pad tips-card reveal d5">
          <div class="section-head"><div class="sh-title">上传建议</div></div>
          <div class="tip"><span class="tip-n mono">01</span> 教材与讲义优先，真题用于命题风格对齐。</div>
          <div class="tip"><span class="tip-n mono">02</span> 图片型 PDF 会自动 OCR，公式转 LaTeX。</div>
          <div class="tip"><span class="tip-n mono">03</span> 同一文件重复上传会自动去重。</div>
          <div class="tip"><span class="tip-n mono">04</span> 文本类文件上传后会真实进入检索库。</div>
        </div>
      </div>
    </div>

    <el-drawer v-model="materialDrawer" :title="activeMaterial?.title || '资料切片'" size="560px">
      <div v-if="activeMaterial" class="drawer-body">
        <div class="dm-meta">
          <span class="chip cyan">{{ activeMaterial.pages }} 页</span>
          <span class="chip">{{ activeMaterial.chunkCount }} 切片</span>
          <span class="chip mint">已向量化</span>
          <span class="tm tiny dim" style="margin-left: auto">{{ dateLabel(activeMaterial.uploadedAt) }} 上传</span>
        </div>
        <div class="dm-note">
          共展示 {{ materialChunks.length }} 条示例切片。每条切片保留标题路径、起止页码与原文偏移，供 AI 讲解引用。
        </div>
        <div v-for="(c, i) in materialChunks" :key="c.id" class="chunk-card" @click="openChunk(c)">
          <div class="cc-head">
            <span class="cc-num mono">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="cc-title">{{ c.heading }}</span>
            <span class="chip">P{{ c.page }}</span>
          </div>
          <p class="cc-text">{{ c.content.slice(0, 150) }}{{ c.content.length > 150 ? '…' : '' }}</p>
          <div class="cc-foot">
            <div class="cc-kps">
              <span v-for="kid in c.kpIds.slice(0, 3)" :key="kid" class="tag">{{ store.kp(kid)?.name }}</span>
            </div>
            <span class="cc-open">查看完整切片 <ChevronRight :size="11" /></span>
          </div>
        </div>
        <div v-if="!materialChunks.length" class="empty-hint">该资料为视频/链接，暂未生成示例切片。可在解析完成后查看。</div>
      </div>
    </el-drawer>

    <el-drawer v-model="chunkDrawer" title="切片详情" size="540px">
      <div v-if="activeChunk" class="drawer-body">
        <div class="cd-head">
          <div class="eyebrow">SOURCE CHUNK</div>
          <h3>{{ activeChunk.heading }}</h3>
          <div class="cd-meta">
            <span><BookOpen :size="12" /> {{ store.material(activeChunk.materialId)?.title }}</span>
            <span class="chip">第 {{ activeChunk.page }} 页</span>
          </div>
        </div>
        <div class="cd-content">{{ activeChunk.content }}</div>
        <div class="cd-kps">
          <span class="tiny dim">关联知识点</span>
          <span v-for="kid in activeChunk.kpIds" :key="kid" class="chip cyan">{{ store.kp(kid)?.name || '未标注' }}</span>
        </div>
        <div class="cd-actions">
          <button class="btn-primary" @click="askChunk(activeChunk)"><Quote :size="14" /> 用这段提问</button>
          <button class="btn-ghost" @click="addChunkCard(activeChunk)"><Plus :size="14" /> 加入闪卡</button>
          <button class="btn-ghost" @click="router.push('/graph')"><ExternalLink :size="14" /> 关联图谱</button>
        </div>
        <div class="cd-note">
          <ScanText :size="13" />
          引用时会自动带上「{{ store.material(activeChunk.materialId)?.title }} P{{ activeChunk.page }}」，点击角标即可回到这里核对原文。
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 980px) { .kpi-row { grid-template-columns: repeat(2, 1fr); } }
.kpi { display: flex; align-items: center; gap: 13px; padding: 16px 18px; }
.kpi-icon { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; background: var(--cyan-soft); color: var(--cyan); border: 1px solid rgba(34,211,238,0.22); }
.kpi-icon.violet { background: var(--violet-soft); color: #c4b5fd; border-color: rgba(139,92,246,0.25); }
.kpi-icon.mint { background: var(--mint-soft); color: var(--mint); border-color: rgba(45,212,191,0.25); }
.kpi-icon.amber { background: var(--amber-soft); color: var(--amber); border-color: rgba(251,191,36,0.25); }
.kpi .stat-value { font-size: 24px; }
.kpi .chip { margin-left: auto; }
.spin { animation: spinSlow 1.8s linear infinite; }

.mat-grid { display: grid; grid-template-columns: 1fr 340px; gap: 16px; margin-top: 16px; }
@media (max-width: 1080px) { .mat-grid { grid-template-columns: 1fr; } }
.side-col { display: flex; flex-direction: column; gap: 16px; }

.mini-search {
  display: flex; align-items: center; gap: 7px; height: 34px; padding: 0 11px;
  border-radius: 10px; border: 1px solid var(--line); background: rgba(10,18,32,0.55); color: var(--text-3);
  min-width: 250px;
}
.mini-search input { flex: 1; background: transparent; border: none; outline: none; color: var(--text); font-size: 11.5px; min-width: 0; }
.clr { cursor: pointer; }
.clr:hover { color: var(--rose); }
@media (max-width: 760px) { .mini-search { min-width: 0; flex: 1; } }

.filter-tabs { display: flex; gap: 4px; margin-bottom: 12px; }
.filter-tabs button {
  height: 28px; padding: 0 12px; border-radius: 8px; font-size: 11px; cursor: pointer;
  border: 1px solid transparent; background: transparent; color: var(--text-3); transition: 0.2s;
}
.filter-tabs button:hover { color: var(--text-2); }
.filter-tabs button.on { color: #9beaf7; background: rgba(34,211,238,0.1); border-color: rgba(34,211,238,0.25); }

.search-results { margin-bottom: 14px; padding: 12px; border-radius: 13px; border: 1px solid rgba(34,211,238,0.2); background: rgba(34,211,238,0.04); }
.sr-head { display: flex; align-items: center; gap: 6px; font-size: 10.5px; color: var(--cyan); margin-bottom: 8px; }
.sr-item { padding: 9px; border-radius: 9px; cursor: pointer; }
.sr-item:hover { background: rgba(255,255,255,0.04); }
.sr-title { font-size: 11.5px; color: var(--text); }
.sr-snippet { font-size: 10.5px; color: var(--text-2); line-height: 1.7; margin-top: 4px; }
.sr-snippet :deep(mark) { background: rgba(34,211,238,0.25); color: #d6fbff; border-radius: 3px; padding: 0 2px; }
.sr-meta { display: flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--text-3); margin-top: 5px; }
.sr-go { margin-left: auto; color: var(--cyan); display: inline-flex; align-items: center; gap: 2px; }

.material-list { display: flex; flex-direction: column; gap: 4px; }
.material-item {
  display: flex; gap: 13px; padding: 14px 12px; border-radius: 13px; transition: 0.2s;
  border: 1px solid transparent;
}
.material-item:hover { background: rgba(255,255,255,0.025); border-color: var(--line); }
.mi-icon { width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; flex: 0 0 auto; background: var(--rose-soft); color: var(--rose); border: 1px solid rgba(251,113,133,0.22); }
.mi-icon.cyan { background: var(--cyan-soft); color: var(--cyan); border-color: rgba(34,211,238,0.22); }
.mi-icon.amber { background: var(--amber-soft); color: var(--amber); border-color: rgba(251,191,36,0.22); }
.mi-icon.mint { background: var(--mint-soft); color: var(--mint); border-color: rgba(45,212,191,0.22); }
.mi-icon.violet { background: var(--violet-soft); color: #c4b5fd; border-color: rgba(139,92,246,0.25); }
.mi-main { flex: 1; min-width: 0; }
.mi-title-row { display: flex; align-items: center; gap: 8px; }
.mi-title { font-size: 13.5px; font-weight: 550; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mi-title-row .chip { padding: 1px 7px; font-size: 9.5px; flex: 0 0 auto; }
.mi-meta { display: flex; align-items: center; gap: 6px; font-size: 10.5px; color: var(--text-3); margin-top: 5px; flex-wrap: wrap; }
.dot { opacity: 0.5; }
.mi-progress { display: flex; align-items: center; gap: 8px; margin-top: 7px; }
.mi-progress .bar { flex: 1; height: 4px; }
.mi-tags { display: flex; gap: 6px; margin-top: 7px; flex-wrap: wrap; }
.tag { font-size: 9.5px; color: var(--text-3); padding: 1px 7px; border-radius: 5px; background: rgba(255,255,255,0.04); border: 1px solid var(--line); }
.mi-actions { display: flex; align-items: center; gap: 6px; }
.icon-mini { width: 30px; height: 30px; border-radius: 8px; display: grid; place-items: center; border: 1px solid var(--line); background: transparent; color: var(--text-3); cursor: pointer; }
.icon-mini:hover { color: var(--rose); border-color: rgba(251,113,133,0.4); }

.pipeline { margin-top: 6px; }
.pipe-file { font-size: 11.5px; color: var(--text-2); margin-bottom: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pipe-steps { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.pipe-step { display: flex; align-items: center; gap: 9px; font-size: 11px; color: var(--text-3); }
.pipe-step.on { color: var(--text-2); }
.ps-dot { width: 20px; height: 20px; border-radius: 50%; display: grid; place-items: center; font-size: 9px; border: 1px solid var(--line); background: rgba(255,255,255,0.03); }
.pipe-step.on .ps-dot { color: var(--cyan); border-color: rgba(34,211,238,0.35); }
.pipe-step.done .ps-dot { color: #04121a; background: var(--mint); border-color: transparent; }
.pipe-foot { display: flex; justify-content: space-between; margin-top: 7px; }
.pipe-idle { display: flex; align-items: center; gap: 12px; padding: 14px; border-radius: 12px; background: rgba(45,212,191,0.06); border: 1px solid rgba(45,212,191,0.2); color: var(--mint); }
.pi-t { font-size: 12px; }
.pi-d { font-size: 10px; color: var(--text-3); margin-top: 2px; }
.pipe-note { font-size: 10px; color: var(--text-3); line-height: 1.75; margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); }

.rq-row { display: grid; grid-template-columns: 78px 1fr 44px; align-items: center; gap: 8px; margin-bottom: 11px; }
.rq-k { font-size: 10.5px; color: var(--text-2); }
.rq-bar { height: 5px; border-radius: 5px; background: rgba(255,255,255,0.07); overflow: hidden; }
.rq-bar i { display: block; height: 100%; background: var(--grad); }
.rq-row .mono { color: var(--text-3); text-align: right; }
.rq-foot { display: flex; align-items: center; justify-content: space-between; font-size: 11px; color: var(--text-2); }
.rq-foot span:first-child { display: inline-flex; align-items: center; gap: 5px; }

.tip { display: flex; gap: 9px; font-size: 10.5px; color: var(--text-3); line-height: 1.65; padding: 6px 0; }
.tip-n { color: var(--cyan); flex: 0 0 auto; }

.drawer-body { display: flex; flex-direction: column; gap: 14px; }
.dm-meta { display: flex; align-items: center; gap: 7px; }
.dm-note { font-size: 10.5px; color: var(--text-3); line-height: 1.7; }
.chunk-card { padding: 13px; border-radius: 12px; border: 1px solid var(--line); background: rgba(255,255,255,0.02); cursor: pointer; transition: 0.2s; }
.chunk-card:hover { border-color: rgba(34,211,238,0.3); background: rgba(34,211,238,0.04); }
.cc-head { display: flex; align-items: center; gap: 8px; }
.cc-num { font-size: 10px; color: var(--cyan); }
.cc-title { font-size: 12px; color: var(--text); flex: 1; }
.cc-text { font-size: 11px; line-height: 1.75; color: var(--text-2); margin: 8px 0; }
.cc-foot { display: flex; align-items: center; justify-content: space-between; }
.cc-kps { display: flex; gap: 5px; flex-wrap: wrap; }
.cc-open { font-size: 9.5px; color: var(--cyan); display: inline-flex; align-items: center; gap: 2px; }
.cd-head h3 { font-size: 16px; margin: 7px 0 0; }
.cd-meta { display: flex; align-items: center; gap: 8px; margin-top: 8px; font-size: 11px; color: var(--text-2); }
.cd-meta span { display: inline-flex; align-items: center; gap: 5px; }
.cd-content { padding: 16px; border-radius: 12px; background: rgba(255,255,255,0.03); border: 1px solid var(--line); font-size: 12.5px; line-height: 1.9; color: #c9d8ee; }
.cd-kps { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.cd-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.cd-note { display: flex; align-items: flex-start; gap: 7px; font-size: 10.5px; color: var(--text-3); line-height: 1.7; padding: 11px; border-radius: 10px; border: 1px dashed var(--line); }
</style>
