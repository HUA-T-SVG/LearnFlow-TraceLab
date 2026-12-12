export type PvState = '就绪' | '运行' | '阻塞' | '结束'
export type PvKind = 'P' | 'V' | 'CPU' | 'DONE'

export interface PvOp {
  pid: string
  kind: PvKind
  sem?: string
  label: string
}

export interface PvSem {
  name: string
  value: number
}

export interface PvProc {
  id: string
  name: string
}

export interface PvScenario {
  id: string
  name: string
  desc: string
  sems: PvSem[]
  procs: PvProc[]
  ops: PvOp[]
  hint: string
}

export interface PvLog {
  step: number
  pid: string
  text: string
  type: 'ok' | 'block' | 'wake' | 'cpu' | 'done'
}

export interface PvRuntime {
  sems: Record<string, { value: number; queue: string[]; holder?: string }>
  states: Record<string, PvState>
  waitingFor: Record<string, string | undefined>
  index: number
  logs: PvLog[]
  deadlock: boolean
  chain: string[]
}

const pcOps: PvOp[] = [
  { pid: 'C', kind: 'P', sem: 'full', label: '申请一个满缓冲区' },
  { pid: 'P', kind: 'P', sem: 'empty', label: '申请一个空缓冲区' },
  { pid: 'P', kind: 'P', sem: 'mutex', label: '进入临界区' },
  { pid: 'P', kind: 'CPU', label: '生产数据并放入缓冲区' },
  { pid: 'P', kind: 'V', sem: 'mutex', label: '退出临界区' },
  { pid: 'P', kind: 'V', sem: 'full', label: '增加一个满缓冲区' },
  { pid: 'C', kind: 'P', sem: 'mutex', label: '进入临界区' },
  { pid: 'C', kind: 'CPU', label: '从缓冲区取走数据' },
  { pid: 'C', kind: 'V', sem: 'mutex', label: '退出临界区' },
  { pid: 'C', kind: 'V', sem: 'empty', label: '增加一个空缓冲区' },
  { pid: 'C', kind: 'DONE', label: '消费完成' },
  { pid: 'P', kind: 'DONE', label: '生产完成' }
]

const philoOps: PvOp[] = [
  { pid: 'P0', kind: 'P', sem: 'F0', label: '拿起左手叉' },
  { pid: 'P1', kind: 'P', sem: 'F1', label: '拿起左手叉' },
  { pid: 'P2', kind: 'P', sem: 'F2', label: '拿起左手叉' },
  { pid: 'P3', kind: 'P', sem: 'F3', label: '拿起左手叉' },
  { pid: 'P4', kind: 'P', sem: 'F4', label: '拿起左手叉' },
  { pid: 'P0', kind: 'P', sem: 'F1', label: '等待右手叉' },
  { pid: 'P1', kind: 'P', sem: 'F2', label: '等待右手叉' },
  { pid: 'P2', kind: 'P', sem: 'F3', label: '等待右手叉' },
  { pid: 'P3', kind: 'P', sem: 'F4', label: '等待右手叉' },
  { pid: 'P4', kind: 'P', sem: 'F0', label: '等待右手叉' }
]

export const pvScenarios: PvScenario[] = [
  {
    id: 'pc',
    name: '生产者-消费者',
    desc: '缓冲区容量 2，empty=2、full=0、mutex=1。观察消费者先阻塞、生产者 V 操作将其唤醒的完整过程。',
    sems: [
      { name: 'empty', value: 2 },
      { name: 'full', value: 0 },
      { name: 'mutex', value: 1 }
    ],
    procs: [
      { id: 'P', name: '生产者' },
      { id: 'C', name: '消费者' }
    ],
    ops: pcOps,
    hint: 'P 操作可能让进程进入阻塞态；V 操作负责唤醒等待队列中的进程。'
  },
  {
    id: 'philo',
    name: '哲学家就餐 · 死锁',
    desc: '5 位哲学家围坐，每人先拿起左手叉、再等待右手叉。观察循环等待如何形成。',
    sems: [
      { name: 'F0', value: 1 },
      { name: 'F1', value: 1 },
      { name: 'F2', value: 1 },
      { name: 'F3', value: 1 },
      { name: 'F4', value: 1 }
    ],
    procs: [
      { id: 'P0', name: '哲学家 0' },
      { id: 'P1', name: '哲学家 1' },
      { id: 'P2', name: '哲学家 2' },
      { id: 'P3', name: '哲学家 3' },
      { id: 'P4', name: '哲学家 4' }
    ],
    ops: philoOps,
    hint: '所有哲学家都持有左叉并等待右叉时，形成循环等待，系统进入死锁。'
  }
]

export function createPvRuntime(sc: PvScenario): PvRuntime {
  const sems: PvRuntime['sems'] = {}
  sc.sems.forEach(s => { sems[s.name] = { value: s.value, queue: [] } })
  const states: Record<string, PvState> = {}
  sc.procs.forEach(p => { states[p.id] = '就绪' })
  return {
    sems,
    states,
    waitingFor: {},
    index: 0,
    logs: [],
    deadlock: false,
    chain: []
  }
}

function detectDeadlock(rt: PvRuntime, sc: PvScenario) {
  rt.deadlock = false
  rt.chain = []
  const active = sc.procs.map(p => p.id).filter(id => rt.states[id] !== '结束')
  if (!active.length || !active.every(id => rt.states[id] === '阻塞')) return

  const chain: string[] = []
  const seen = new Set<string>()
  let cur: string | undefined = active[0]
  while (cur && !seen.has(cur)) {
    seen.add(cur)
    chain.push(cur)
    const sem = rt.waitingFor[cur]
    if (!sem) return
    chain.push(sem)
    const holder = rt.sems[sem]?.holder
    if (!holder) return
    cur = holder
  }
  if (cur === active[0] && chain.length > 2) {
    rt.deadlock = true
    rt.chain = chain
  }
}

export function stepPv(rt: PvRuntime, sc: PvScenario): PvLog | null {
  if (rt.deadlock || rt.index >= sc.ops.length) return null
  const op = sc.ops[rt.index]
  const pid = op.pid
  let log: PvLog

  if (op.kind === 'P') {
    const sem = rt.sems[op.sem!]
    if (sem.value > 0) {
      sem.value -= 1
      sem.holder = pid
      rt.states[pid] = '运行'
      rt.waitingFor[pid] = undefined
      log = {
        step: rt.index + 1, pid, type: 'ok',
        text: `${pid} 执行 P(${op.sem})：${op.sem} 减为 ${sem.value}，成功获得资源`
      }
    } else {
      sem.queue.push(pid)
      rt.states[pid] = '阻塞'
      rt.waitingFor[pid] = op.sem
      log = {
        step: rt.index + 1, pid, type: 'block',
        text: `${pid} 执行 P(${op.sem})：${op.sem}=0，阻塞并加入等待队列`
      }
    }
  } else if (op.kind === 'V') {
    const sem = rt.sems[op.sem!]
    sem.value += 1
    if (sem.queue.length) {
      const w = sem.queue.shift()!
      rt.states[w] = '就绪'
      rt.waitingFor[w] = undefined
      sem.holder = w
      sem.value -= 1
      log = {
        step: rt.index + 1, pid, type: 'wake',
        text: `${pid} 执行 V(${op.sem})：唤醒 ${w}，${op.sem} 由 ${w} 接管`
      }
    } else {
      sem.holder = undefined
      log = {
        step: rt.index + 1, pid, type: 'ok',
        text: `${pid} 执行 V(${op.sem})：${op.sem} 加为 ${sem.value}，无等待进程`
      }
    }
    rt.states[pid] = '就绪'
  } else if (op.kind === 'CPU') {
    rt.states[pid] = '运行'
    log = {
      step: rt.index + 1, pid, type: 'cpu',
      text: `${pid} 进入运行态：${op.label}`
    }
  } else {
    rt.states[pid] = '结束'
    log = {
      step: rt.index + 1, pid, type: 'done',
      text: `${pid} 完成，进入结束态`
    }
  }

  rt.logs.unshift(log)
  rt.index += 1
  detectDeadlock(rt, sc)
  return log
}
