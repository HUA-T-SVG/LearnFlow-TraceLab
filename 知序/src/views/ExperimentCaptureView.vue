<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useProjectRoom, devices } from '@/api/projectRoom'
import { newOperationId, useTransfers, type Transfer } from '@/api/transfers'
import SendToDevice from '@/components/SendToDevice.vue'
import { ElMessage } from 'element-plus'
import {
  AlertTriangle, AudioLines, Camera, CheckCircle2, FolderOpen, FolderPlus,
  ImagePlus, Mic, Monitor, Radio, RefreshCw, Smartphone, Square, Tablet, UploadCloud
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import {
  TRACELAB_BASE, assetUrl, toError, tracelabApi,
  type TraceLabAsset, type TraceLabProject, type TraceLabTrace
} from '@/api/tracelab'

type UploadState = 'idle' | 'ready' | 'uploading' | 'done' | 'error' | 'queued'

const projects = ref<TraceLabProject[]>([])
const projectId = ref('')
const assets = ref<TraceLabAsset[]>([])
const traces = ref<TraceLabTrace[]>([])

const loadingProjects = ref(true)
const dataLoading = ref(false)
const backendDown = ref(false)
const lastError = ref('')

const createOpen = ref(false)
const creating = ref(false)
const newTitle = ref('')
const newCourse = ref('')
const newDesc = ref('')

const photoInput = ref<HTMLInputElement | null>(null)
const audioInput = ref<HTMLInputElement | null>(null)

const photoState = ref<UploadState>('idle')
const photoProgress = ref(0)
const photoError = ref('')
const photoPreview = ref('')
const photoBlob = ref<Blob | null>(null)
const photoName = ref('board.jpg')
const photoOriginalBytes = ref(0)
const photoCompressedBytes = ref(0)
const photoSize = ref('')

const audioState = ref<UploadState>('idle')
const audioProgress = ref(0)
const audioError = ref('')
const audioPreview = ref('')
const audioBlob = ref<Blob | null>(null)
const audioName = ref('recording.webm')
const audioHint = ref('')
const recording = ref(false)
const recordSeconds = ref(0)
const recordedStartSec = ref(0)

const canRecord = typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia

let mediaStream: MediaStream | null = null
let recorder: MediaRecorder | null = null
let recordTimer: number | undefined
let dataToken = 0

const selectedProject = computed(() => projects.value.find(item => item.id === projectId.value))
const imageAssets = computed(() => assets.value.filter(item => item.asset_type !== 'audio_clip'))
const audioAssets = computed(() => assets.value.filter(item => item.asset_type === 'audio_clip'))
const isBusy = computed(() => photoState.value === 'uploading' || audioState.value === 'uploading')

function messageOf(error: unknown) {
  return toError(error).message
}

function markBackendDown(error: unknown) {
  const parsed = toError(error)
  if (parsed.isNetworkError) backendDown.value = true
  return parsed.message
}

const scope = JSON.stringify([TRACELAB_BASE, useAuthStore().user?.username || ''])
const cacheKey = 'tracelab.projects.' + scope
const selectedKey = 'tracelab.selected.' + scope
const photoId = ref('')
const audioId = ref('')
const activeFocus = ref('')
const focusNotice = ref('')
let incoming = ''
let refreshTimer = 0
let projectToken = 0
let disposed = false

const { pending, saving, storageError, discard, enqueue, send, flush } = useTransfers(scope, item => {
  if (item.projectId !== projectId.value) return
  if (photoId.value === item.operationId) photoState.value = 'done'
  if (audioId.value === item.operationId) audioState.value = 'done'
  scheduleRefresh()
})

const { device, status, connected, peers, connect, handoff } = useProjectRoom(
  projectId,
  () => { scheduleRefresh(); void flush() },
  scheduleRefresh,
  (id, sender) => {
    incoming = id
    focusNotice.value = devices[sender] + '发来了接续请求'
    scheduleRefresh()
  },
  () => {
    ElMessage.warning('当前项目已删除')
    projects.value = projects.value.filter(p => p.id !== projectId.value)
    projectId.value = ''
    rememberProjects()
    void loadProjects()
  }
)
const projectLocked = computed(() => isBusy.value || recording.value ||
  (!!projectId.value && [photoState.value, audioState.value].includes('ready')))

async function discardTransfer(task: Transfer) {
  if (!await discard(task)) return
  if (photoId.value === task.operationId) cancelPhoto()
  if (audioId.value === task.operationId) cancelAudio()
}

function scheduleRefresh() {
  if (disposed || refreshTimer) return
  refreshTimer = window.setTimeout(() => {
    refreshTimer = 0
    void loadProjectData()
  }, 120)
}

async function pages<T>(fetchPage: (offset: number) => Promise<{ rows: T[]; total: number }>, key: (item: T) => string) {
  const values = new Map<string, T>()
  let offset = 0
  while (true) {
    const page = await fetchPage(offset)
    for (const row of page.rows) values.set(key(row), row)
    offset += page.rows.length
    if (offset >= page.total || !page.rows.length) return [...values.values()]
  }
}

function rememberProjects() {
  // Only project descriptors are needed to start an offline capture.
  try {
    localStorage.setItem(cacheKey, JSON.stringify(projects.value.map(({ id, title, course_name, created_at }) =>
      ({ id, title, course_name, created_at }))))
  } catch { storageError.value = '无法保存项目列表，离线时请不要关闭此页面。' }
}

function chooseProject() {
  let remembered: string | null = null
  try { remembered = localStorage.getItem(selectedKey) } catch { /* 仅使用本页的选择 */ }
  const found = projects.value.find(p => p.id === projectId.value) || projects.value.find(p => p.id === remembered)
  projectId.value = found?.id || projects.value[0]?.id || ''
}

async function loadProjects() {
  const token = ++projectToken
  loadingProjects.value = true
  try {
    const list = await pages<TraceLabProject>(async offset => {
      const { projects, total } = await tracelabApi.listProjects(offset)
      return { rows: projects, total }
    }, row => row.id)
    if (token !== projectToken || disposed) return
    projects.value = list
    backendDown.value = false
    lastError.value = ''
    rememberProjects()
    chooseProject()
  } catch (error) {
    if (token !== projectToken || disposed) return
    backendDown.value = true
    lastError.value = messageOf(error)
  } finally {
    if (token === projectToken) loadingProjects.value = false
  }
}

async function loadProjectData() {
  const id = projectId.value
  if (!id || disposed) return
  const token = ++dataToken
  dataLoading.value = true
  try {
    const [photos, errors, project] = await Promise.all([
      pages<TraceLabAsset>(async offset => {
        const { assets, total } = await tracelabApi.listAssets(id, offset)
        return { rows: assets, total }
      }, row => row.asset_id),
      pages<TraceLabTrace>(async offset => {
        const { traces, total } = await tracelabApi.listTraces(id, offset)
        return { rows: traces, total }
      }, row => row.trace_id),
      tracelabApi.getProject(id)
    ])
    if (token !== dataToken || id !== projectId.value) return
    assets.value = photos
    traces.value = errors
    if (selectedProject.value) selectedProject.value.counts = project.counts
    backendDown.value = false
    lastError.value = ''
    if (incoming) {
      const target = incoming
      await nextTick()
      if (id !== projectId.value || incoming !== target) return
      const el = document.getElementById('focus-' + target)
      incoming = ''
      if (!el) {
        focusNotice.value = ''
        ElMessage.warning('暂时没有找到这条记录，请刷新后重试')
        return
      }
      activeFocus.value = target
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      ElMessage.success(focusNotice.value + '，已定位到对应记录')
    }
  } catch (error) {
    if (token !== dataToken) return
    lastError.value = markBackendDown(error)
    if (toError(error).status === 404) void loadProjects()
  } finally {
    if (token === dataToken) dataLoading.value = false
  }
}

async function refreshAll() {
  await loadProjects()
  if (!connected.value) connect()
  await loadProjectData()
  void flush()
}

watch(projectId, (id, previous) => {
  ++dataToken
  assets.value = []
  traces.value = []
  incoming = activeFocus.value = focusNotice.value = ''
  dataLoading.value = false
  if (previous) {
    cancelPhoto()
    cancelAudio()
  }
  if (id) {
    try { localStorage.setItem(selectedKey, id) } catch { /* storage disabled */ }
    scheduleRefresh()
  }
}, { flush: 'sync' })

function openCreate() {
  newTitle.value = ''
  newCourse.value = ''
  newDesc.value = ''
  createOpen.value = true
}

async function submitProject() {
  const title = newTitle.value.trim()
  const course = newCourse.value.trim()
  if (!title) {
    ElMessage.warning('给项目起个名字，比如「线性回归实验」')
    return
  }
  if (!course) {
    ElMessage.warning('填一下所属课程，方便后续按课程归档')
    return
  }
  creating.value = true
  try {
    const project = await tracelabApi.createProject({ title, course_name: course, description: newDesc.value.trim() })
    projects.value = [{ ...project, counts: { assets: 0, traces: 0, experiments: 0 } }, ...projects.value]
    projectId.value = project.id
    ++projectToken
    loadingProjects.value = false
    rememberProjects()
    createOpen.value = false
    ElMessage.success('项目已创建，可以开始上传素材了')
  } catch (error) {
    ElMessage.error(messageOf(error))
  } finally {
    creating.value = false
  }
}

function pickPhoto() {
  if (isBusy.value) return
  photoInput.value?.click()
}

async function acceptPhoto(file: File | undefined | null) {
  if (!file) return
  if (!file.type.startsWith('image/')) {
    ElMessage.warning('请选择图片文件（JPG / PNG / HEIC）')
    return
  }
  photoError.value = ''
  try {
    const originalProject = projectId.value
    const compressed = await compressImage(file)
    if (disposed || (originalProject && originalProject !== projectId.value)) return
    photoId.value = ''
    photoOriginalBytes.value = file.size
    photoCompressedBytes.value = compressed.blob.size
    photoSize.value = `${compressed.width} × ${compressed.height}`
    if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
    photoPreview.value = URL.createObjectURL(compressed.blob)
    photoBlob.value = compressed.blob
    const baseName = file.name.replace(/\.[^.]+$/, '') || 'board'
    photoName.value = compressed.blob === file ? file.name : `${baseName}.jpg`
    photoState.value = 'ready'
  } catch {
    ElMessage.error('这张图片读不出来，换一张试试；iPhone 的 HEIC 请先在相册里导出为 JPG')
  }
}

function onPhotoChange(event: Event) {
  const input = event.target as HTMLInputElement
  acceptPhoto(input.files?.[0])
  input.value = ''
}

function onPhotoDrop(event: DragEvent) {
  if (isBusy.value) return
  acceptPhoto(event.dataTransfer?.files?.[0])
}

async function compressImage(file: File): Promise<{ blob: Blob; width: number; height: number }> {
  const bitmap = await loadBitmap(file)
  const maxEdge = 1600
  const ratio = Math.min(1, maxEdge / Math.max(bitmap.width, bitmap.height))
  const width = Math.max(1, Math.round(bitmap.width * ratio))
  const height = Math.max(1, Math.round(bitmap.height * ratio))

  if (ratio === 1 && file.size <= 500 * 1024) {
    return { blob: file, width: bitmap.width, height: bitmap.height }
  }

  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  if (!context) return { blob: file, width: bitmap.width, height: bitmap.height }
  context.drawImage(bitmap, 0, 0, width, height)
  const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.82))
  return { blob: blob || file, width, height }
}

function loadBitmap(file: File): Promise<ImageBitmap | HTMLImageElement> {
  if (typeof createImageBitmap === 'function') {
    return createImageBitmap(file)
  }
  return new Promise((resolve, reject) => {
    const image = new Image()
    const url = URL.createObjectURL(file)
    image.onload = () => {
      URL.revokeObjectURL(url)
      resolve(image)
    }
    image.onerror = () => {
      URL.revokeObjectURL(url)
      reject(new Error('image decode failed'))
    }
    image.src = url
  })
}

function cancelPhoto() {
  photoId.value = ''
  if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
  photoPreview.value = ''
  photoBlob.value = null
  photoState.value = 'idle'
  photoProgress.value = 0
  photoError.value = ''
  photoOriginalBytes.value = 0
  photoCompressedBytes.value = 0
  photoSize.value = ''
}

async function submitMedia(photo: boolean) {
  const file = photo ? photoBlob.value : audioBlob.value
  const state = photo ? photoState : audioState
  const progress = photo ? photoProgress : audioProgress
  const errorText = photo ? photoError : audioError
  const operation = photo ? photoId : audioId
  if (!selectedProject.value || !file || !['ready', 'error'].includes(state.value)) return
  const id = newOperationId()
  operation.value = id
  state.value = 'uploading'
  progress.value = 0
  errorText.value = ''
  try {
    await enqueue({
      operationId: id,
      projectId: selectedProject.value.id,
      projectTitle: selectedProject.value.title,
      deviceSource: device.value,
      created: Date.now(),
      assetType: photo ? 'blackboard_photo' : 'audio_clip',
      file,
      filename: photo ? photoName.value : audioName.value,
      audioTimestampSec: photo ? 0 : recordedStartSec.value
    }, percent => { progress.value = percent })
    if (operation.value === id && state.value === 'uploading') {
      // A different tab may already have delivered the stored operation.
      state.value = pending.value.some(row => row.operationId === id) ? 'queued' : 'done'
    }
  } catch (error) {
    if (operation.value !== id) return
    state.value = 'error'
    errorText.value = messageOf(error)
  }
}

function pickAudio() {
  if (isBusy.value) return
  audioInput.value?.click()
}

function onAudioChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) acceptAudioFile(file)
  input.value = ''
}

function acceptAudioFile(file: File) {
  if (!file.type.startsWith('audio/')) {
    ElMessage.warning('请选择音频文件（m4a / mp3 / wav / webm）')
    return
  }
  if (audioPreview.value) URL.revokeObjectURL(audioPreview.value)
  audioId.value = ''
  audioBlob.value = file
  audioName.value = file.name || 'recording'
  audioPreview.value = URL.createObjectURL(file)
  recordedStartSec.value = 0
  audioState.value = 'ready'
  audioError.value = ''
  audioHint.value = ''
}

async function startRecording() {
  if (isBusy.value) return
  if (!canRecord) {
    audioHint.value = '当前浏览器不支持网页录音，请点「选择录音文件」'
    ElMessage.warning('当前浏览器不支持网页录音，请从手机选择录音文件')
    return
  }
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch {
    audioHint.value = '麦克风权限被拒绝，可改为选择录音文件'
    ElMessage.warning('麦克风不可用或权限被拒绝，可改为选择录音文件')
    return
  }

  const mimeType = pickAudioMime()
  recorder = mimeType ? new MediaRecorder(mediaStream, { mimeType }) : new MediaRecorder(mediaStream)
  const chunks: BlobPart[] = []
  recorder.ondataavailable = event => {
    if (event.data.size) chunks.push(event.data)
  }
  const recordingProject = projectId.value
  recorder.onstop = () => {
    if (disposed || recordingProject !== projectId.value) { stopStream(); return }
    const type = recorder?.mimeType || 'audio/webm'
    const blob = new Blob(chunks, { type })
    const suffix = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'
    acceptRecordedAudio(blob, `课堂录音_${formatClock(recordedStartSec.value).replace(/:/g, '')}.${suffix}`)
    stopStream()
  }

  recordedStartSec.value = Math.floor(Date.now() / 1000)
  recordSeconds.value = 0
  recording.value = true
  audioHint.value = ''
  recorder.start()
  recordTimer = window.setInterval(() => { recordSeconds.value += 1 }, 1000)
}

function pickAudioMime() {
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
  return candidates.find(item => MediaRecorder.isTypeSupported?.(item)) || ''
}

function stopRecording() {
  if (!recorder || recorder.state === 'inactive') return
  recorder.stop()
  recording.value = false
  if (recordTimer) {
    clearInterval(recordTimer)
    recordTimer = undefined
  }
}

function stopStream() {
  mediaStream?.getTracks().forEach(track => track.stop())
  mediaStream = null
  recorder = null
}

function acceptRecordedAudio(blob: Blob, name: string) {
  if (audioPreview.value) URL.revokeObjectURL(audioPreview.value)
  audioId.value = ''
  audioBlob.value = blob
  audioName.value = name
  audioPreview.value = URL.createObjectURL(blob)
  audioState.value = 'ready'
  audioError.value = ''
}

function cancelAudio() {
  audioId.value = ''
  if (recording.value) stopRecording()
  if (audioPreview.value) URL.revokeObjectURL(audioPreview.value)
  audioPreview.value = ''
  audioBlob.value = null
  audioState.value = 'idle'
  audioProgress.value = 0
  audioError.value = ''
  recordedStartSec.value = 0
  recordSeconds.value = 0
}

function uploadAudio() { return submitMedia(false) }
function uploadPhoto() { return submitMedia(true) }

function formatKB(bytes: number) {
  if (!bytes) return '0 KB'
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function formatClock(seconds: number) {
  if (!seconds) return '--:--:--'
  return new Date(seconds * 1000).toLocaleTimeString('zh-CN', { hour12: false })
}

function formatTimer(seconds: number) {
  const mm = Math.floor(seconds / 60).toString().padStart(2, '0')
  const ss = (seconds % 60).toString().padStart(2, '0')
  return `${mm}:${ss}`
}

function formatDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (input: number) => String(input).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function typeLabel(assetType: string) {
  if (assetType === 'blackboard_photo') return '课堂板书'
  if (assetType === 'handwriting') return '手写草图'
  if (assetType === 'slide_page') return '课件页'
  return '素材'
}

function firstVars(summary: Record<string, string>) {
  return Object.entries(summary || {}).slice(0, 3)
}

onMounted(() => {
  try {
    const cached = JSON.parse(localStorage.getItem(cacheKey) || '[]')
    if (Array.isArray(cached)) projects.value = cached
    chooseProject()
  } catch { /* Online refresh below restores invalid cache. */ }
  void loadProjects()
  window.addEventListener('online', loadProjects)
})

onUnmounted(() => {
  disposed = true
  ++dataToken
  clearTimeout(refreshTimer)
  window.removeEventListener('online', loadProjects)
  if (recordTimer) clearInterval(recordTimer)
  if (recorder && recorder.state !== 'inactive') recorder.stop()
  stopStream()
  if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
  if (audioPreview.value) URL.revokeObjectURL(audioPreview.value)
})
</script>

<template>
  <div class="capture-page">
    <PageHeader
      eyebrow="EXPERIMENT CAPTURE"
      title="实验采集"
      desc="在手机、平板和电脑上打开同一项目，实时查看素材和异常。点记录下方的「发到」可在另一台设备继续。"
    >
      <template #actions>
        <button class="btn-ghost" :disabled="!projectId || projectLocked" @click="$router.push({ path: '/workbench', query: { project: projectId } })">
          <Monitor :size="14" /> 实验工作台
        </button>
        <button class="btn-ghost" :disabled="loadingProjects" @click="refreshAll">
          <RefreshCw :size="14" /> 刷新
        </button>
        <button class="btn-primary" :disabled="projectLocked || creating" @click="openCreate">
          <FolderPlus :size="15" /> 新建项目
        </button>
      </template>
    </PageHeader>

    <div v-if="backendDown" class="offline-bar glass">
      <AlertTriangle :size="16" />
      <div class="offline-text">
        <b>连不上实验服务</b>
        <span class="tiny">{{ lastError || `请确认后端已在 ${TRACELAB_BASE} 启动` }}</span>
      </div>
      <button class="btn-ghost" @click="refreshAll">重新连接</button>
    </div>

    <section class="glass card-pad project-bar reveal d1">
      <div class="pb-left">
        <div class="pb-label">当前实验项目</div>
        <el-select
          v-model="projectId" class="project-select" placeholder="选择一个项目" filterable
          :loading="loadingProjects && !projects.length" :disabled="projectLocked || creating"
        >
          <el-option v-for="item in projects" :key="item.id" :label="item.title" :value="item.id">
            <span>{{ item.title }}</span>
            <span class="option-course">{{ item.course_name }}</span>
          </el-option>
        </el-select>
        <div v-if="selectedProject" class="proj-meta">
          <span class="chip cyan">{{ selectedProject.course_name }}</span>
          <span class="tiny dim mono">{{ selectedProject.id }}</span>
          <span class="tiny dim">创建于 {{ formatDate(selectedProject.created_at) }}</span>
        </div>
        <div v-else class="proj-meta">
          <span class="tiny dim">还没有项目，点右上角「新建项目」建一个，或在电脑端用 API 创建。</span>
        </div>
        <span v-if="projectLocked" class="tiny dim">上传或取消本次采集后即可切换项目</span>
      </div>
      <div class="pb-stats">
        <div class="pb-stat"><b>{{ assets.length }}</b><span>素材</span></div>
        <div class="pb-stat"><b>{{ traces.length }}</b><span>报错</span></div>
        <div class="pb-stat"><b>{{ selectedProject?.counts?.experiments ?? 0 }}</b><span>实验</span></div>
      </div>
    </section>

    <section class="glass sync-panel" :class="{live: connected}" aria-label="设备同步">
      <div class="sync-row">
        <div class="sync-title" role="status">
          <Radio :size="17" />
          <strong>{{ projectId ? status : '等待选择项目' }}</strong>
          <span v-if="connected" class="tiny">同项目 {{ Object.values(peers).reduce((a, b) => a + b, 0) }} 个连接</span>
          <button v-else-if="projectId" class="mini-link" @click="connect">重新连接</button>
        </div>
        <div class="device-list" role="group" aria-label="本机设备类型">
          <span class="tiny">本机</span>
          <button v-for="(label, key) in devices" :key="key" :data-device="key" :aria-pressed="device === key"
            :title="'切换本机身份为' + label" @click="device = key">
            <component :is="key === 'phone' ? Smartphone : key === 'tablet' ? Tablet : Monitor" :size="14" />
            {{ label }}<i v-if="peers[key]" :title="peers[key] + ' 个连接'" />
          </button>
        </div>
      </div>
      <div v-if="status === '连接被拒绝'" role="alert" class="error-line">实时连接被拒绝，请检查服务端允许的来源和设备配置后重新连接。</div>
      <div v-else-if="status === '连接异常'" role="alert" class="error-line">实时同步多次失败，正在自动重试。请检查网络、服务地址和允许的来源。</div>
      <div v-if="focusNotice && activeFocus" class="sync-row notice">
        <span>{{ focusNotice }} · {{ activeFocus }}</span>
        <button class="mini-link" @click="activeFocus = focusNotice = ''">取消高亮</button>
      </div>
      <div v-if="storageError" role="alert" class="error-line">{{ storageError }}</div>
      <div v-if="pending.length" class="outbox">
        <div class="sync-row">
          <b>本机待传 · {{ pending.length }}</b>
          <span class="tiny">恢复连接后传到原项目，上传成功后自动清除本机副本</span>
        </div>
        <div v-for="task in pending" :key="task.operationId" class="transfer">
          <div class="transfer-info">
            <div>{{ task.filename }} · {{ formatKB(task.file.size) }}</div>
            <div class="tiny">{{ task.projectTitle }} · {{ task.projectId }} · {{ devices[task.deviceSource] }}</div>
            <div v-if="task.error" class="error-line">{{ task.error }}{{ task.blocked ? '，已暂停自动重试' : '' }}</div>
          </div>
          <span v-if="saving.has(task.operationId)" class="tiny">上传中…</span>
          <template v-else>
            <span v-if="status === '离线'" class="tiny">等待联网</span>
            <button v-else class="mini-link" @click="send(task)">重试上传</button>
            <button class="mini-link remove" @click="discardTransfer(task)">移除</button>
          </template>
        </div>
      </div>
    </section>

    <div class="capture-grid">
      <section class="glass card-pad capture-card reveal d2">
        <div class="section-head">
          <div class="sh-title">板书照片</div>
          <span class="chip cyan"><Camera :size="11" /> {{ devices[device] }}采集</span>
          <div class="sh-right tiny dim">长边压到 1600px 再传</div>
        </div>

        <div
          class="drop-zone" :class="{ filled: !!photoPreview }"
          @click="pickPhoto" @dragover.prevent @drop.prevent="onPhotoDrop"
        >
          <img v-if="photoPreview" :src="photoPreview" class="photo-preview" alt="板书预览" />
          <div v-else class="drop-empty">
            <ImagePlus :size="26" />
            <div class="drop-title">点这里拍照或选择板书</div>
            <div class="tiny dim">支持 JPG / PNG / HEIC，也可把图片拖进来</div>
          </div>
          <span v-if="photoState === 'uploading'" class="upload-badge">上传中 {{ photoProgress }}%</span>
        </div>

        <div v-if="photoPreview" class="meta-row">
          <span class="chip">原图 {{ formatKB(photoOriginalBytes) }}</span>
          <span class="chip mint">压缩后 {{ formatKB(photoCompressedBytes) }}</span>
          <span v-if="photoSize" class="chip violet">{{ photoSize }}</span>
        </div>

        <el-progress v-if="photoState === 'uploading'" :percentage="photoProgress" :stroke-width="6" :show-text="false" class="upload-progress" />

        <div v-if="photoState === 'error'" class="error-line">
          <AlertTriangle :size="13" /> {{ photoError }}
        </div>
        <div v-if="photoState === 'done'" class="ok-line">
          <CheckCircle2 :size="13" /> 已上传，可在下方素材库查看
        </div>

        <input
          ref="photoInput" type="file" accept="image/*" capture="environment" hidden
          @change="onPhotoChange"
        />

        <div class="card-foot">
          <template v-if="photoState === 'idle'">
            <button class="btn-ghost" :disabled="isBusy" @click="pickPhoto">
              <Camera :size="13" /> 拍照 / 选图
            </button>
          </template>
          <template v-else-if="photoState === 'ready'">
            <button class="btn-ghost" @click="pickPhoto">重新选择</button>
            <button class="btn-ghost" @click="cancelPhoto">取消</button>
            <button class="btn-primary" :disabled="!projectId" @click="uploadPhoto">
              <UploadCloud :size="14" /> 上传板书
            </button>
          </template>
          <template v-else-if="photoState === 'uploading'">
            <span class="tiny dim">正在传到 {{ TRACELAB_BASE }} …</span>
          </template>
          <template v-else-if="photoState === 'queued'">
            <span class="tiny">查看上方本机待传队列</span>
            <button class="btn-ghost" @click="cancelPhoto">再传一张</button>
          </template>
          <template v-else-if="photoState === 'error'">
            <button class="btn-ghost" @click="cancelPhoto">取消</button>
            <button class="btn-primary" :disabled="!projectId" @click="uploadPhoto">重试上传</button>
          </template>
          <template v-else>
            <button class="btn-ghost" @click="cancelPhoto">再传一张</button>
          </template>
        </div>
      </section>

      <section class="glass card-pad capture-card reveal d3">
        <div class="section-head">
          <div class="sh-title">课堂录音</div>
          <span class="chip mint"><Mic :size="11" /> 绑定时间戳</span>
          <div class="sh-right tiny dim">{{ canRecord ? '可直接录音，也可选文件' : '当前浏览器需选择录音文件' }}</div>
        </div>

        <div class="audio-stage" :class="{ rec: recording }">
          <template v-if="recording">
            <div class="recording-row">
              <div class="rec-dot" />
              <div class="rec-info">
                <div class="rec-time mono">{{ formatTimer(recordSeconds) }}</div>
                <div class="tiny dim">正在录音 · 起点 {{ formatClock(recordedStartSec) }}</div>
              </div>
              <div class="wave"><i v-for="n in 5" :key="n" :style="{ animationDelay: `${n * 0.12}s` }" /></div>
            </div>
            <button class="btn-primary" @click="stopRecording"><Square :size="13" /> 停止并保存</button>
          </template>

          <template v-else-if="audioPreview">
            <audio :src="audioPreview" controls class="audio-player" />
            <div class="audio-meta">
              <span class="tiny dim">{{ audioName }}</span>
              <span v-if="recordedStartSec" class="chip amber">录制起点 {{ formatClock(recordedStartSec) }}</span>
              <span v-else class="chip">来自本地文件</span>
            </div>
          </template>

          <template v-else>
            <div class="audio-empty">
              <AudioLines :size="26" />
              <div class="drop-title">录一段课堂讲解，或选本地录音</div>
              <div class="tiny dim">{{ audioHint || '录音开始时间会一起存下来，方便以后按时间找板书' }}</div>
            </div>
            <div class="audio-actions">
              <button class="btn-primary" :disabled="!canRecord || isBusy" @click="startRecording">
                <Mic :size="14" /> 开始录音
              </button>
              <button class="btn-ghost" :disabled="isBusy" @click="pickAudio">
                <AudioLines :size="13" /> 选择录音文件
              </button>
            </div>
          </template>
        </div>

        <el-progress v-if="audioState === 'uploading'" :percentage="audioProgress" :stroke-width="6" :show-text="false" class="upload-progress" />

        <div v-if="audioState === 'error'" class="error-line">
          <AlertTriangle :size="13" /> {{ audioError }}
        </div>
        <div v-if="audioState === 'done'" class="ok-line">
          <CheckCircle2 :size="13" /> 已上传，可在下方素材库播放
        </div>

        <input ref="audioInput" type="file" accept="audio/*" hidden @change="onAudioChange" />

        <div class="card-foot">
          <template v-if="audioState === 'ready'">
            <button class="btn-ghost" @click="cancelAudio">取消</button>
            <button class="btn-primary" :disabled="!projectId" @click="uploadAudio">
              <UploadCloud :size="14" /> 上传录音
            </button>
          </template>
          <template v-else-if="audioState === 'uploading'">
            <span class="tiny dim">正在上传录音…</span>
          </template>
          <template v-else-if="audioState === 'queued'">
            <span class="tiny">查看上方本机待传队列</span>
            <button class="btn-ghost" @click="cancelAudio">再录一段</button>
          </template>
          <template v-else-if="audioState === 'error'">
            <button class="btn-ghost" @click="cancelAudio">取消</button>
            <button class="btn-primary" :disabled="!projectId" @click="uploadAudio">重试上传</button>
          </template>
          <template v-else-if="audioState === 'done'">
            <button class="btn-ghost" @click="cancelAudio">再录一段</button>
          </template>
        </div>
      </section>
    </div>

    <section class="glass card-pad library reveal d4">
      <div class="section-head">
        <div class="sh-title">该项目已上传的素材</div>
        <span class="chip mint"><FolderOpen :size="11" /> {{ assets.length }} 个</span>
        <div class="sh-right">
          <button class="btn-ghost" :disabled="!projectId || dataLoading" @click="loadProjectData">
            <RefreshCw :size="13" /> 刷新列表
          </button>
        </div>
      </div>

      <div v-if="!projectId" class="empty-inline">先在上方选一个项目</div>
      <div v-else-if="dataLoading && !assets.length" class="empty-inline">正在读取这个项目的素材…</div>
      <div v-else-if="!assets.length" class="empty-inline">
        这个项目还没有素材。上传的板书和录音会出现在这里，刷新页面也不会丢。
      </div>
      <div v-else class="asset-columns">
        <div class="asset-col">
          <div class="col-title">板书与图片 <span class="dim">{{ imageAssets.length }}</span></div>
          <div v-if="imageAssets.length" class="photo-grid">
            <div v-for="item in imageAssets" :key="item.asset_id" class="photo-entry"
              :id="'focus-' + item.asset_id" :class="{ 'handoff-focus': activeFocus === item.asset_id }">
            <a class="photo-item"
              :href="assetUrl(item.file_url)" target="_blank" rel="noreferrer"
            >
              <img :src="assetUrl(item.file_url)" :alt="item.asset_id" loading="lazy" />
              <div class="photo-meta">
                <span class="chip">{{ typeLabel(item.asset_type) }}</span>
                <span v-if="item.recognition?.state==='running'" class="chip">识别中</span>
                <span v-else-if="item.recognition?.state==='ready'" class="chip">已识别</span>
                <span class="tiny dim">{{ formatDate(item.created_at) }}</span>
              </div>
            </a>
            <SendToDevice :device="device" :peers="peers" @send="handoff($event, 'asset', item.asset_id)" />
            </div>
          </div>
          <div v-else class="col-empty tiny dim">还没有图片</div>
        </div>

        <div class="asset-col">
          <div class="col-title">课堂录音 <span class="dim">{{ audioAssets.length }}</span></div>
          <div v-if="audioAssets.length" class="audio-list">
            <div v-for="item in audioAssets" :key="item.asset_id" class="audio-item"
              :id="'focus-' + item.asset_id" :class="{ 'handoff-focus': activeFocus === item.asset_id }">
              <audio :src="assetUrl(item.playback_url || item.file_url)" controls :preload="item.playback_url ? 'none' : 'metadata'" />
              <span v-if="item.transcription?.state==='running'" class="chip">正在转写</span>
              <span v-else-if="item.transcription?.state==='ready'" class="chip">已转写 · 工作台可回听</span>
              <span v-else-if="item.transcription?.state==='failed'" class="chip">转写中断 · 工作台可继续</span>
              <div class="audio-foot">
                <span class="tiny dim">
                  {{ item.audio_timestamp_sec ? `录制起点 ${formatClock(item.audio_timestamp_sec)}` : '本地文件上传' }}
                </span>
                <span class="tiny dim mono">{{ formatDate(item.created_at) }}</span>
              </div>
              <SendToDevice :device="device" :peers="peers" @send="handoff($event, 'asset', item.asset_id)" />
            </div>
          </div>
          <div v-else class="col-empty tiny dim">还没有录音</div>
        </div>
      </div>
    </section>

    <section class="glass card-pad trace-panel reveal d5">
      <div class="section-head">
        <div class="sh-title">同一项目捕获到的异常</div>
        <span class="chip rose">{{ traces.length }} 条</span>
        <div class="sh-right tiny dim">电脑端捕获钩子上报的原始报错</div>
      </div>

      <div v-if="!traces.length" class="empty-inline">
        还没有报错。在实验代码里接入 <code>tracelab_hook</code> 后运行一次出错脚本，这里会出现记录。
      </div>
      <div v-else class="trace-list">
        <article v-for="item in traces" :key="item.trace_id" class="trace-item"
          :id="'focus-' + item.trace_id" :class="{ 'handoff-focus': activeFocus === item.trace_id }">
          <div class="trace-head">
            <span class="chip rose">{{ item.error_type }}</span>
            <span class="trace-time tiny dim">{{ formatDate(item.created_at) }}</span>
            <span class="chip" :class="item.is_resolved ? 'mint' : 'amber'">
              {{ item.is_resolved ? '已修复' : '待处理' }}
            </span>
          </div>
          <div class="trace-message">{{ item.error_message }}</div>
          <div class="trace-vars">
            <span v-for="[name, shape] in firstVars(item.tensor_summary)" :key="name" class="chip">
              {{ name }}: {{ shape }}
            </span>
            <span class="tiny dim mono">{{ item.trace_id }}</span>
          </div>
          <SendToDevice :device="device" :peers="peers" @send="handoff($event, 'trace', item.trace_id)" />
        </article>
      </div>
    </section>

    <el-dialog v-model="createOpen" width="min(440px, 94vw)" append-to-body>
      <template #header>
        <div class="dialog-head">
          <div class="sh-title">新建实验项目</div>
          <div class="tiny dim">同一项目下的素材与报错会归到一起</div>
        </div>
      </template>
      <div class="dialog-body">
        <label class="field-label">项目名称</label>
        <el-input v-model="newTitle" placeholder="例如：线性回归与梯度下降实验" maxlength="200" />
        <label class="field-label">所属课程</label>
        <el-input v-model="newCourse" placeholder="例如：机器学习" maxlength="120" />
        <label class="field-label">实验目标（可选）</label>
        <el-input v-model="newDesc" type="textarea" :rows="3" placeholder="一句话写清楚这次要验证什么" maxlength="2000" />
      </div>
      <template #footer>
        <el-button @click="createOpen = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitProject">创建并选中</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.capture-page { display: flex; flex-direction: column; gap: 18px; }
.sync-panel { padding: 14px 20px; font-size: 13px; }
.sync-row, .sync-title, .device-list, .device-list button, .transfer {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
}
.sync-row { justify-content: space-between; }
.sync-panel .tiny { color: var(--text-2); font-size: 12px; }
.sync-title { color: var(--amber); }
.sync-panel.live .sync-title { color: var(--mint); }
.device-list { gap: 5px; }
.device-list span { margin-right: 6px; }
.device-list button, .mini-link {
  background: transparent; color: var(--text-2); border: 1px solid transparent;
  border-radius: 8px; padding: 7px 10px; font: inherit; cursor: pointer; gap: 5px;
}
.device-list button:hover { background: var(--cyan-soft); }
.device-list button[aria-pressed=true] { color: var(--cyan); border-color: var(--line-strong); background: var(--cyan-soft); }
.device-list i { width: 5px; height: 5px; background: var(--mint); border-radius: 50%; }
.mini-link { padding: 6px 3px; color: var(--cyan); white-space: nowrap; }
.mini-link:hover { text-decoration: underline; }
.remove { color: var(--text-2); }
.outbox, .transfer, .notice { border-top: 1px solid var(--line); padding-top: 12px; margin-top: 12px; }
.transfer-info { min-width: 0; flex: 1; overflow-wrap: anywhere; }
.outbox b { color: var(--amber); }
.notice { color: var(--cyan); }
.photo-entry { min-width: 0; border-radius: 12px; }
.handoff-focus { outline: 2px solid var(--cyan); outline-offset: 3px; background: var(--cyan-soft); scroll-margin: 20px; }
.trace-head { flex-wrap: wrap; }
.trace-vars .chip, .trace-head .chip, .audio-meta, .proj-meta, .audio-foot { overflow-wrap: anywhere; white-space: normal; }
@media (max-width: 760px) {
  .sync-panel { padding: 13px 14px; }
  .device-list { width:100%; justify-content: space-between; gap: 1px; }
  .device-list button { padding: 9px 6px; }
  .device-list span { margin: 0; }
  .offline-bar { flex-wrap: wrap; }
  .offline-text { flex: 1 1 160px; }
}

.offline-bar {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 16px; border-color: rgba(251, 113, 133, 0.3);
  color: #ffb8c4; background: linear-gradient(120deg, rgba(251, 113, 133, 0.12), rgba(251, 191, 36, 0.06));
}
.offline-text { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.offline-text b { font-size: 13px; }
.offline-text span { color: var(--text-2); word-break: break-all; }
.offline-bar .btn-ghost { margin-left: auto; }

.project-bar { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; }
.pb-left { display: flex; flex-direction: column; gap: 9px; min-width: 0; }
.pb-label { font-size: 11px; letter-spacing: 0.08em; color: var(--text-3); }
.project-select { width: 360px; max-width: 100%; }
.option-course { float: right; margin-left: 14px; font-size: 11px; color: var(--text-3); }
.proj-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.pb-stats { margin-left: auto; display: flex; gap: 20px; }
.pb-stat { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; }
.pb-stat b { font-family: var(--font-mono); font-size: 19px; font-weight: 600; }
.pb-stat span { font-size: 10.5px; color: var(--text-3); letter-spacing: 0.06em; }

.capture-grid { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 18px; }
.capture-card { display: flex; flex-direction: column; gap: 12px; min-height: 330px; }

.drop-zone {
  position: relative; border: 1px dashed var(--line-strong); border-radius: var(--radius-sm);
  min-height: 210px; display: grid; place-items: center; cursor: pointer;
  background: rgba(255, 255, 255, 0.015); overflow: hidden; transition: 0.2s;
}
.drop-zone:hover { border-color: rgba(34, 211, 238, 0.45); background: rgba(34, 211, 238, 0.04); }
.drop-zone.filled { border-style: solid; cursor: zoom-in; min-height: 240px; }
.drop-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; color: var(--text-2); padding: 24px; text-align: center; }
.drop-title { font-size: 13px; color: var(--text); }
.photo-preview { width: 100%; height: 240px; object-fit: contain; background: rgba(0, 0, 0, 0.25); }
.upload-badge {
  position: absolute; right: 12px; bottom: 12px; padding: 4px 10px; border-radius: 20px;
  font-size: 11px; background: rgba(5, 9, 18, 0.82); border: 1px solid var(--line-strong); color: var(--cyan);
}

.meta-row, .card-foot { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.card-foot { margin-top: auto; }
.card-foot .btn-primary { margin-left: auto; }
.upload-progress { width: 100%; }
.error-line { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #ffb8c4; }
.ok-line { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #9df3e7; }

.audio-stage {
  border: 1px solid var(--line); border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.02); padding: 18px; min-height: 210px;
  display: flex; flex-direction: column; justify-content: center; gap: 14px;
}
.audio-stage.rec { border-color: rgba(251, 113, 133, 0.4); background: rgba(251, 113, 133, 0.05); }
.audio-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; color: var(--text-2); }
.audio-actions { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; }
.audio-player { width: 100%; height: 40px; }
.audio-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.rec-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--rose); box-shadow: 0 0 12px var(--rose); animation: breathe 1.6s ease-in-out infinite; }
.rec-info { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.rec-time { font-size: 30px; color: #ffd0d8; }
.recording-row { display: flex; align-items: center; gap: 12px; }
.wave { display: flex; align-items: flex-end; gap: 4px; height: 34px; }
.wave i { display: block; width: 4px; height: 12px; border-radius: 3px; background: linear-gradient(180deg, #fb7185, #fbbf24); animation: wave 0.9s ease-in-out infinite; }
@keyframes wave { 0%, 100% { height: 8px; opacity: 0.5; } 50% { height: 30px; opacity: 1; } }
.audio-stage .btn-primary { align-self: flex-start; }

.library { display: flex; flex-direction: column; gap: 12px; }
.asset-columns { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 22px; }
.col-title { font-size: 12px; color: var(--text-2); margin-bottom: 10px; display: flex; gap: 6px; align-items: baseline; }
.photo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 10px; }
.photo-item {
  display: block; border: 1px solid var(--line); border-radius: 12px; overflow: hidden;
  background: rgba(0, 0, 0, 0.18); text-decoration: none; color: inherit; transition: 0.2s;
}
.photo-item:hover { border-color: rgba(34, 211, 238, 0.4); transform: translateY(-2px); }
.photo-item img { width: 100%; height: 126px; object-fit: cover; display: block; }
.photo-meta { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 8px 10px; flex-wrap: wrap; }
.photo-meta .chip { white-space: nowrap; }
.audio-list { display: flex; flex-direction: column; gap: 10px; }
.audio-item {
  border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
  background: rgba(0, 0, 0, 0.16); display: flex; flex-direction: column; gap: 6px;
}
.audio-item audio { width: 100%; height: 34px; }
.audio-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.empty-inline {
  padding: 26px 4px; text-align: center; font-size: 12.5px; color: var(--text-3);
  border: 1px dashed var(--line); border-radius: 12px;
}
.empty-inline code { color: var(--cyan); font-family: var(--font-mono); font-size: 11.5px; }

.trace-panel { display: flex; flex-direction: column; gap: 10px; }
.trace-list { display: flex; flex-direction: column; gap: 10px; }
.trace-item {
  border: 1px solid var(--line); border-radius: 13px; padding: 12px 14px;
  background: rgba(0, 0, 0, 0.16); display: flex; flex-direction: column; gap: 8px;
}
.trace-head { display: flex; align-items: center; gap: 9px; }
.trace-time { margin-left: auto; }
.trace-message { font-size: 12.5px; color: var(--text-2); line-height: 1.6; word-break: break-word; }
.trace-vars { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }

.dialog-head { display: flex; flex-direction: column; gap: 4px; }
.dialog-body { display: flex; flex-direction: column; gap: 6px; }
.field-label { font-size: 11.5px; color: var(--text-3); margin-top: 8px; }
.dialog-body :deep(.el-input), .dialog-body :deep(.el-textarea) { margin-bottom: 4px; }

@media (max-width: 1180px) {
  .capture-grid, .asset-columns { grid-template-columns: minmax(0, 1fr); }
  .project-select { width: 100%; }
  .project-bar { align-items: flex-start; }
  .pb-stats { margin-left: 0; width: 100%; justify-content: flex-start; gap: 28px; }
  .pb-stat { align-items: flex-start; }
}
@media (max-width: 760px) {
  .capture-page { gap: 14px; }
  .card-foot .btn-primary { margin-left: 0; }
  .photo-grid { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
  .capture-card .sh-right, .trace-panel .sh-right { display: none; }
}
</style>
