export type VmAlgo = 'FIFO' | 'LRU' | 'OPT' | 'CLOCK'

export const VM_ALGOS: VmAlgo[] = ['FIFO', 'LRU', 'OPT', 'CLOCK']

function mulberry32(seed: number) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** 64 KB 虚拟地址空间上的局部性访问序列 */
export function buildVmTrace(n = 240): number[] {
  const rand = mulberry32(408001)
  const addrs: number[] = []
  let seq = 0
  let loop = 0
  for (let i = 0; i < n; i++) {
    const r = rand()
    if (r < 0.55) {
      seq = (seq + 64) % (32 * 1024)
      addrs.push(0x1000 + seq)
    } else if (r < 0.8) {
      loop = (loop + 128) % (8 * 1024)
      addrs.push(0x9000 + loop)
    } else {
      addrs.push(0x1000 + Math.floor(rand() * 512) * 64)
    }
  }
  return addrs
}

export interface VmResult {
  pages: number[]
  faults: number
  hits: number
  faultRate: number
  timeline: number[]
  frames: (number | null)[]
  distinctPages: number
  offsetBits: number
  pageBits: number
  frameCount: number
}

export function maxFramesFor(pageSizeKB: number) {
  return Math.max(2, Math.min(12, Math.floor(64 / pageSizeKB)))
}

export function simulateVm(
  addresses: number[],
  pageSizeKB: number,
  frameCount: number,
  algo: VmAlgo
): VmResult {
  const pageBytes = pageSizeKB * 1024
  const pages = addresses.map(a => Math.floor(a / pageBytes))
  const n = Math.max(1, Math.min(frameCount, maxFramesFor(pageSizeKB)))
  const slots: (number | null)[] = Array(n).fill(null)
  const meta: number[] = Array(n).fill(0)
  let tick = 0
  let fifoPtr = 0
  let clockPtr = 0
  let faults = 0
  let hits = 0
  const timeline: number[] = []

  for (let i = 0; i < pages.length; i++) {
    const page = pages[i]
    const hitSlot = slots.indexOf(page)
    tick++
    if (hitSlot >= 0) {
      hits++
      if (algo === 'LRU') meta[hitSlot] = tick
      if (algo === 'CLOCK') meta[hitSlot] = 1
    } else {
      faults++
      let victim = slots.indexOf(null)
      if (victim < 0) {
        if (algo === 'FIFO') {
          victim = fifoPtr
          fifoPtr = (fifoPtr + 1) % n
        } else if (algo === 'LRU') {
          victim = meta.indexOf(Math.min(...meta))
        } else if (algo === 'OPT') {
          let farthest = -1
          victim = 0
          for (let s = 0; s < n; s++) {
            let next = Infinity
            for (let j = i + 1; j < pages.length; j++) {
              if (pages[j] === slots[s]) { next = j; break }
            }
            if (next === Infinity) { victim = s; break }
            if (next > farthest) { farthest = next; victim = s }
          }
        } else {
          while (meta[clockPtr] === 1) {
            meta[clockPtr] = 0
            clockPtr = (clockPtr + 1) % n
          }
          victim = clockPtr
          clockPtr = (clockPtr + 1) % n
        }
      }
      slots[victim] = page
      meta[victim] = algo === 'CLOCK' ? 1 : tick
    }
    timeline.push(faults)
  }

  const offsetBits = Math.log2(pageBytes)
  return {
    pages,
    faults,
    hits,
    faultRate: faults / Math.max(1, pages.length),
    timeline,
    frames: slots,
    distinctPages: new Set(pages).size,
    offsetBits,
    pageBits: 16 - offsetBits,
    frameCount: n
  }
}

export function vmCurve(addresses: number[], pageSizeKB: number, algo: VmAlgo) {
  const max = maxFramesFor(pageSizeKB)
  return Array.from({ length: max - 1 }, (_, i) => {
    const frames = i + 2
    return { frames, faults: simulateVm(addresses, pageSizeKB, frames, algo).faults }
  })
}
