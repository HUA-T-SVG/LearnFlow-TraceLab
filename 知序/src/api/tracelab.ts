// TraceLab 实验服务的唯一入口：所有请求、错误文案和文件地址都从这里走，
// 页面里不直接拼 URL，换成线上地址时只改 VITE_TRACELAB_API_BASE。

const DEFAULT_BASE = 'http://127.0.0.1:8000'

export const TRACELAB_BASE = (import.meta.env.VITE_TRACELAB_API_BASE || DEFAULT_BASE).replace(/\/+$/, '')

export interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
}

export interface TraceLabProject {
  id: string
  title: string
  course_name: string
  description: string
  created_at: string
  counts?: { assets: number; traces: number; experiments: number }
}

export interface BoardRegion {
  x: number
  y: number
  w: number
  h: number
  text: string
  review: boolean
}

export interface Recognition {
  state: 'off' | 'idle' | 'running' | 'failed' | 'ready'
  mode: 'off' | 'ocr' | 'ocr_flash'
  ticket: string
  note: string
  regions: BoardRegion[]
  review_text: string
  cached: boolean
  pages: number
  tokens: number | null
}

export interface AudioTranscript {
  state: 'off' | 'idle' | 'running' | 'failed' | 'ready'
  note: string
  ticket: string
  duration_ms: number
  cached: boolean
  segments: {start_ms:number; end_ms:number; text:string}[]
}

export interface TraceLabAsset {
  asset_id: string
  project_id: string
  device_source: string
  asset_type: string
  file_url: string
  playback_url?: string
  raw_content: string
  corrected_content: string
  confidence: number | null
  recognition?: Recognition | null
  transcription?: AudioTranscript | null
  uncertain_boxes: unknown[]
  audio_timestamp_sec: number
  created_at: string
}

export interface TraceLabTrace {
  trace_id: string
  project_id: string
  error_type: string
  error_message: string
  code_snippet: string
  tensor_summary: Record<string, string>
  matched_concept: string
  evidence_ids: string[]
  unlocked_level: number
  is_resolved: boolean
  created_at: string
  hint_l1?: string
  hint_l2?: string
  hint_l3?: string
}

export class TraceLabError extends Error {
  code: number
  status: number

  constructor(message: string, code = -1, status = 0) {
    super(message)
    this.name = 'TraceLabError'
    this.code = code
    this.status = status
  }

  get isNetworkError() {
    return this.status === 0
  }
}

function toError(error: unknown): TraceLabError {
  if (error instanceof TraceLabError) return error
  return new TraceLabError(error instanceof Error ? error.message : '请求失败，请稍后重试')
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 15000)
  try {
    response = await fetch(`${TRACELAB_BASE}${path}`, { ...init, signal: controller.signal })
  } catch {
    throw new TraceLabError(`连不上实验服务 ${TRACELAB_BASE}，请确认后端已启动`)
  } finally {
    clearTimeout(timeout)
  }

  const body = (await response.json().catch(() => null)) as ApiEnvelope<T> | null
  if (!response.ok || !body || body.code !== 0) {
    throw new TraceLabError(body?.message || `请求失败（HTTP ${response.status}）`, body?.code ?? response.status, response.status)
  }
  return body.data
}

export function assetUrl(fileUrl: string): string {
  if (!fileUrl) return ''
  if (/^https?:\/\//i.test(fileUrl)) return fileUrl
  return `${TRACELAB_BASE}${fileUrl.startsWith('/') ? '' : '/'}${fileUrl}`
}

export interface UploadPayload {
  operationId?: string
  projectId: string
  deviceSource: 'phone' | 'tablet' | 'pc'
  assetType: 'blackboard_photo' | 'audio_clip' | 'handwriting' | 'slide_page'
  file: Blob
  filename: string
  audioTimestampSec?: number
}

export function uploadAsset(payload: UploadPayload, onProgress?: (percent: number) => void): Promise<TraceLabAsset> {
  return new Promise((resolve, reject) => {
    const form = new FormData()
    if (payload.operationId !== undefined) form.append('operation_id', payload.operationId)
    form.append('project_id', payload.projectId)
    form.append('device_source', payload.deviceSource)
    form.append('asset_type', payload.assetType)
    form.append('audio_timestamp_sec', String(payload.audioTimestampSec ?? 0))
    form.append('file', payload.file, payload.filename)

    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${TRACELAB_BASE}/api/v1/assets/upload`)
    xhr.timeout = 120000
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100))
    }
    xhr.onload = () => {
      let body: ApiEnvelope<TraceLabAsset> | null = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        body = null
      }
      if (xhr.status >= 200 && xhr.status < 300 && body?.code === 0) {
        resolve(body.data)
        return
      }
      reject(new TraceLabError(body?.message || `上传失败（HTTP ${xhr.status}）`, body?.code ?? xhr.status, xhr.status))
    }
    xhr.onerror = () => reject(new TraceLabError('上传失败：连不上实验服务，请确认后端已启动'))
    xhr.ontimeout = () => reject(new TraceLabError('上传超时，请检查网络后重试'))
    xhr.send(form)
  })
}

export interface ExperimentRun {
  experiment_id: string
  run_name: string
  hyperparams: Record<string, unknown>
  metrics: Record<string, unknown>
  hypothesis_note: string
  linked_asset_ids: string[]
  created_at: string
}
export type EvidenceMark = {box:[number, number, number, number]} | {seconds:number}
export type LabEvent = { id: string; at: string; positions?:Record<string,EvidenceMark> } & (
  { kind: 'run'; data: ExperimentRun } |
  { kind: 'trace'; data: TraceLabTrace } |
  { kind: 'asset'; data: TraceLabAsset }
)
export type LabStats = { total_runs: number; total_errors: number; resolved_errors: number; total_assets: number }
export interface LabSnapshot { project: TraceLabProject; events: LabEvent[]; stats: LabStats }
const projectPath = (id: string) => '/api/v1/projects/' + encodeURIComponent(id)

export const tracelabApi = {
  transcribe: (asset: TraceLabAsset, ticket: string) => request<TraceLabAsset>(
    projectPath(asset.project_id) + '/assets/' + encodeURIComponent(asset.asset_id) + '/transcribe',
    {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticket,consent:true})}),
  recognize: (asset: TraceLabAsset, info: Recognition) => request<TraceLabAsset>(
    projectPath(asset.project_id) + '/assets/' + encodeURIComponent(asset.asset_id) + '/recognize',
    {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticket:info.ticket,mode:info.mode})}),
  workbench: (id: string) => request<LabSnapshot>(projectPath(id) + '/workbench'),
  report: (id: string) => request<{ markdown: string; stats: LabStats }>(projectPath(id) + '/report'),
  resolve: (id: string, project: string) => request<TraceLabTrace>('/api/v1/traces/' + encodeURIComponent(id) + '/resolve?project_id=' + encodeURIComponent(project), {method: 'PATCH'}),
  evidence: (project: string, record: string, asset: string, attach: boolean, mark?:EvidenceMark) => request(
    projectPath(project) + '/records/' + encodeURIComponent(record) + '/evidence/' + encodeURIComponent(asset),
    {method: attach ? 'PUT' : 'DELETE', ...(mark ? {headers:{'Content-Type':'application/json'},body:JSON.stringify(mark)} : {})}),

  listProjects: (offset = 0) => request<{ total: number; projects: TraceLabProject[] }>(`/api/v1/projects?limit=100&offset=${offset}`),

  getProject: (id: string) => request<TraceLabProject>('/api/v1/projects/' + encodeURIComponent(id)),

  createProject: (payload: { title: string; course_name: string; description?: string }) =>
    request<TraceLabProject>('/api/v1/projects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),

  listAssets: (projectId: string, offset = 0) =>
    request<{ total: number; assets: TraceLabAsset[] }>(`/api/v1/projects/${encodeURIComponent(projectId)}/assets?limit=100&offset=${offset}`),

  listTraces: (projectId: string, offset = 0) =>
    request<{ total: number; traces: TraceLabTrace[] }>(`/api/v1/projects/${encodeURIComponent(projectId)}/traces?limit=100&offset=${offset}`)
}

export { toError }
