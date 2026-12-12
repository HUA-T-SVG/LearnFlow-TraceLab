export type CacheMapping = 'direct' | '2way' | '4way' | '8way' | 'full'

export interface CacheConfig {
  capacityKB: number
  blockSize: number
  mapping: CacheMapping
  addressBits?: number
}

export interface CacheLayout {
  lines: number
  assoc: number
  sets: number
  offsetBits: number
  indexBits: number
  tagBits: number
  valid: boolean
}

export const CACHE_SIZES = [1, 2, 4, 8, 16, 32, 64]

export function cacheLayout(cfg: CacheConfig): CacheLayout {
  const addressBits = cfg.addressBits ?? 32
  const lines = Math.max(1, Math.floor((cfg.capacityKB * 1024) / cfg.blockSize))
  const wanted = cfg.mapping === 'full' ? lines : Number(cfg.mapping.replace('way', ''))
  const assoc = Math.max(1, Math.min(wanted, lines))
  const rawSets = Math.max(1, Math.floor(lines / assoc))
  const sets = 2 ** Math.floor(Math.log2(rawSets))
  const effAssoc = Math.floor(lines / sets)
  const offsetBits = Math.log2(cfg.blockSize)
  const indexBits = Math.log2(sets)
  const tagBits = addressBits - indexBits - offsetBits
  return {
    lines,
    assoc: effAssoc,
    sets,
    offsetBits,
    indexBits,
    tagBits,
    valid: tagBits > 0 && Number.isInteger(offsetBits) && Number.isInteger(indexBits)
  }
}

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

export function buildCacheTrace(n = 4000): number[] {
  const rand = mulberry32(4082026)
  const addrs: number[] = []
  let seq = 0
  let loop = 0
  for (let i = 0; i < n; i++) {
    const r = rand()
    if (r < 0.55) {
      seq = (seq + 64) % (24 * 1024)
      addrs.push(0x10000 + seq)
    } else if (r < 0.8) {
      loop = (loop + 32) % (4 * 1024)
      addrs.push(0x20000 + loop)
    } else {
      addrs.push(0x30000 + Math.floor(rand() * 256) * 64)
    }
  }
  return addrs
}

export interface CacheSimulation {
  hits: number
  misses: number
  hitRate: number
  recent: boolean[]
  layout: CacheLayout
}

export function simulateCache(cfg: CacheConfig, trace = buildCacheTrace()): CacheSimulation {
  const layout = cacheLayout(cfg)
  if (!layout.valid) {
    return { hits: 0, misses: trace.length, hitRate: 0, recent: [], layout }
  }
  const sets: number[][] = Array.from({ length: layout.sets }, () => [])
  let hits = 0
  const recent: boolean[] = []
  for (const addr of trace) {
    const block = Math.floor(addr / cfg.blockSize)
    const setIdx = block % layout.sets
    const tag = Math.floor(block / layout.sets)
    const arr = sets[setIdx]
    const pos = arr.indexOf(tag)
    if (pos >= 0) {
      hits++
      arr.splice(pos, 1)
      arr.push(tag)
      recent.push(true)
    } else {
      arr.push(tag)
      if (arr.length > layout.assoc) arr.shift()
      recent.push(false)
    }
    if (recent.length > 48) recent.shift()
  }
  return { hits, misses: trace.length - hits, hitRate: hits / trace.length, recent, layout }
}

export function cacheCurve(blockSize: number, mapping: CacheMapping) {
  const trace = buildCacheTrace()
  return CACHE_SIZES.map(capacityKB => ({
    capacityKB,
    hitRate: simulateCache({ capacityKB, blockSize, mapping }, trace).hitRate
  }))
}
