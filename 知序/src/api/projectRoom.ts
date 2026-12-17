import { computed, onUnmounted, ref, watch, type Ref } from 'vue'
import { ElMessage } from 'element-plus'
import { TraceLabError, tracelabApi, TRACELAB_BASE } from './tracelab'

export const devices = { phone: '手机', tablet: '平板', pc: '电脑' }
export type Device = keyof typeof devices
export type FocusType = 'asset' | 'trace'

function initialDevice(): Device {
  try {
    const saved = sessionStorage.getItem('tracelab.device')
    if (saved && Object.hasOwn(devices, saved)) return saved as Device
  } catch { /* 浏览器禁止存储时按屏幕宽度选择 */ }
  return innerWidth < 700 ? 'phone' : innerWidth < 1100 ? 'tablet' : 'pc'
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

function isDevice(value: unknown): value is Device {
  return typeof value === 'string' && Object.hasOwn(devices, value)
}

function validCounts(value: unknown): value is Partial<Record<Device, number>> {
  return isRecord(value) && Object.entries(value).every(([name, count]) =>
    isDevice(name) && typeof count === 'number' && Number.isSafeInteger(count) && count >= 0)
}

export function useProjectRoom(
  projectId: Ref<string>,
  onConnect: () => void,
  onChange: () => void,
  onFocus: (targetId: string, sender: Device) => void,
  onDelete: () => void
) {
  const device = ref<Device>(initialDevice())
  const status = ref<'连接中' | '同步中' | '离线' | '重连中' | '未连接' | '连接异常' | '连接被拒绝'>('未连接')
  const peers = ref<Partial<Record<Device, number>>>({})
  const connected = computed(() => status.value === '同步中')
  let socket: WebSocket | undefined
  let timer = 0
  let pulse = 0
  let attempt = 0
  let lastPong = 0
  let stopped = false
  let generation = 0

  function stop() {
    generation++
    window.clearTimeout(timer)
    window.clearInterval(pulse)
    const old = socket
    socket = undefined
    old?.close()
    peers.value = {}
    status.value = navigator.onLine ? '未连接' : '离线'
  }

  function retry(denied = false) {
    stop()
    if (!navigator.onLine || stopped || !projectId.value) return
    // 握手被拒时浏览器通常只报告 1006。只有项目接口明确返回项目不存在才切换。
    const current = generation
    const id = projectId.value
    void tracelabApi.getProject(id).catch(error => {
      if (current !== generation || stopped || id !== projectId.value) return
      if (error instanceof TraceLabError && error.status === 404 && error.code === 40401) {
        stop()
        onDelete()
      }
    })
    if (denied) {
      status.value = '连接被拒绝'
      return
    }
    attempt++
    status.value = attempt >= 3 ? '连接异常' : '重连中'
    timer = window.setTimeout(connect, Math.min(15000, 1000 * 2 ** Math.min(4, attempt - 1)) + Math.random() * 400)
  }

  function send(event: string, payload: object) {
    if (socket?.readyState !== WebSocket.OPEN) return false
    socket.send(JSON.stringify({event, sender: device.value, timestamp: Math.floor(Date.now()/1000), payload}))
    return true
  }

  function connect() {
    stop()
    if (stopped || !projectId.value || !navigator.onLine) return
    status.value = attempt >= 3 ? '连接异常' : attempt ? '重连中' : '连接中'
    const url = new URL(TRACELAB_BASE + '/ws/' + encodeURIComponent(projectId.value), location.href)
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
    url.searchParams.set('device', device.value)
    let ws: WebSocket
    try { ws = new WebSocket(url) } catch { retry(); return }
    socket = ws
    timer = window.setTimeout(retry, 12000)
    ws.onclose = e => {
      if (socket !== ws) return
      if (e.code === 4404) { stop(); onDelete() }
      else retry(e.code === 1008)
    }
    ws.onmessage = e => {
      if (socket !== ws) return
      let frame: unknown
      try { frame = JSON.parse(e.data) } catch { return }
      if (!isRecord(frame)) return
      const { event, sender, payload } = frame
      if (typeof event !== 'string' || !isRecord(payload)) return
      if (event === 'ROOM_STATE') {
        if (!validCounts(payload.devices) || !payload.devices[device.value]) return
        peers.value = payload.devices
        if (connected.value) return
        clearTimeout(timer)
        attempt = 0
        status.value = '同步中'
        lastPong = Date.now()
        pulse = window.setInterval(() => {
          if (Date.now() - lastPong > 45000 || !send('PING', {})) retry()
        }, 20000)
        // Subscribe before reading a fresh snapshot to close the reconnect gap.
        onConnect()
      } else if (event === 'PONG') lastPong = Date.now()
      else if (['ASSET_ADDED','ASSET_CORRECTED','RECOGNITION_CHANGED','ERROR_CAPTURED','TRACE_RESOLVED','EXPERIMENT_LOGGED','EVIDENCE_CHANGED'].includes(event)) onChange()
      else if (event === 'HANDOFF_FOCUS' && payload.target_device === device.value && isDevice(sender)
        && typeof payload.target_id === 'string' && payload.target_id) onFocus(payload.target_id, sender)
      else if (event === 'HANDOFF_RESULT' && isDevice(payload.target_device)
        && typeof payload.sent === 'number' && Number.isSafeInteger(payload.sent) && payload.sent >= 0) {
        if (payload.sent) ElMessage.success('已发送至' + devices[payload.target_device])
        else ElMessage.warning('对方暂未连接，请在目标设备上打开同一项目')
      } else if (event === 'ERROR' && typeof payload.message === 'string') ElMessage.warning(payload.message)
    }
  }

  function handoff(target: Device, type: FocusType, id: string) {
    if (!connected.value || !send('HANDOFF_FOCUS', {target_device: target, focus_type: type, target_id: id})) {
      ElMessage.warning('请等待实时连接恢复')
    }
  }

  function resume() {
    if (document.hidden) return
    if (!connected.value || Date.now() - lastPong > 40000 || !send('PING', {})) connect()
    else onChange()
  }

  watch([projectId, device], () => {
    try { sessionStorage.setItem('tracelab.device', device.value) } catch { /* 仅在本页保留 */ }
    attempt = 0
    connect()
  }, { immediate: true, flush: 'sync' })
  window.addEventListener('offline', stop)
  window.addEventListener('online', connect)
  window.addEventListener('pagehide', stop)
  window.addEventListener('pageshow', resume)
  document.addEventListener('visibilitychange', resume)
  onUnmounted(() => {
    stopped = true
    stop()
    window.removeEventListener('offline', stop)
    window.removeEventListener('online', connect)
    window.removeEventListener('pagehide', stop)
    window.removeEventListener('pageshow', resume)
    document.removeEventListener('visibilitychange', resume)
  })
  return { status, device, peers, connected, connect, handoff }
}
