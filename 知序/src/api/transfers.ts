import { onMounted, onUnmounted, shallowRef, ref } from 'vue'
import { uploadAsset, toError, type UploadPayload } from './tracelab'

export interface Transfer extends UploadPayload {
  operationId: string
  projectTitle: string
  created: number
  error?: string
  blocked?: boolean
}

export function newOperationId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join('')
}

// Use separate storage for each API and local demo account. Only committed IDB
// transactions count as durable, even if the request itself already succeeded.
export function useTransfers(scope: string, completed: (item: Transfer) => void) {
  const pending = shallowRef<Transfer[]>([])
  const saving = ref(new Set<string>())
  const storageError = ref('')
  let db: IDBDatabase | undefined
  let opening: Promise<IDBDatabase> | undefined
  let stopped = false
  let draining = false
  let tick = 0
  let channel: BroadcastChannel | undefined
  const name = 'tracelab.outbox.' + scope

  function open() {
    if (!opening) opening = new Promise<IDBDatabase>((resolve, reject) => {
      const req = indexedDB.open(name, 1)
      req.onupgradeneeded = () => req.result.createObjectStore('uploads', { keyPath: 'operationId' })
      req.onerror = () => reject(req.error)
      req.onsuccess = () => { db = req.result; resolve(db) }
    })
    return opening
  }

  async function transact<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>) {
    const connection = await open()
    return new Promise<T>((resolve, reject) => {
      const tx = connection.transaction('uploads', mode)
      const req = run(tx.objectStore('uploads'))
      tx.oncomplete = () => resolve(req.result)
      tx.onabort = () => reject(tx.error)
    })
  }

  function unavailable() {
    storageError.value = '本机存储不可用或空间不足，请保留原文件并检查浏览器存储权限。'
  }

  async function reload() {
    try {
      const all: Transfer[] = await transact('readonly', s => s.getAll())
      pending.value = all.sort((a, b) => a.created - b.created)
    } catch { unavailable() }
  }

  async function remove(id: string) {
    await transact('readwrite', s => s.delete(id))
    await reload()
    channel?.postMessage(id)
  }

  async function discard(item: Transfer) {
    if (saving.value.has(item.operationId)) return
    if (!window.confirm('移除本机待传文件？已送达服务器的素材不会被删除。')) return
    try {
      await remove(item.operationId)
      return true
    } catch { unavailable() }
  }

  async function send(item: Transfer, progress?: (n: number) => void) {
    const id = item.operationId
    if (saving.value.has(id) || stopped || !navigator.onLine) return
    saving.value.add(id)
    try {
      const stored: Transfer | undefined = await transact('readonly', s => s.get(id))
      if (!stored || stopped) return
      try {
        await uploadAsset(stored, progress)
      } catch (e) {
        const error = toError(e)
        const blocked = error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status)
        // A second tab may already have confirmed/deleted this operation.
        await transact('readwrite', s => {
          const req = s.get(id)
          req.onsuccess = () => {
            if (req.result) s.put({ ...req.result, blocked, error: error.message })
          }
          return req
        })
        channel?.postMessage(id)
        await reload()
        return
      }
      await remove(id)
      if (!stopped) completed(stored)
    } catch { unavailable() }
    finally { saving.value.delete(id); if (stopped && !saving.value.size) db?.close() }
  }

  async function enqueue(item: Transfer, progress: (n: number) => void) {
    try {
      await transact('readwrite', s => s.add(item))
      storageError.value = ''
    } catch {
      unavailable()
      throw new Error('无法保存到本机，尚未发送。请保留文件并重试。')
    }
    channel?.postMessage(item.operationId)
    await reload()
    await send(item, progress)
  }

  async function flush() {
    if (draining || stopped || !navigator.onLine) return
    draining = true
    try {
      await reload()
      for (const item of pending.value) {
        if (stopped || !navigator.onLine) break
        if (!item.blocked) await send(item)
      }
    } finally { draining = false }
  }

  onMounted(() => {
    if ('BroadcastChannel' in window) {
      channel = new BroadcastChannel(name)
      channel.onmessage = () => void reload()
    }
    if (navigator.onLine) void flush()
    else void reload()
    window.addEventListener('online', flush)
    tick = window.setInterval(() => { if (pending.value.length) void flush() }, 15000)
  })
  onUnmounted(() => {
    stopped = true
    channel?.close()
    clearInterval(tick)
    window.removeEventListener('online', flush)
    // Let any in-flight transaction finish before releasing this connection.
    if (!saving.value.size) db?.close()
  })
  return { pending, saving, storageError, discard, enqueue, send, flush }
}
