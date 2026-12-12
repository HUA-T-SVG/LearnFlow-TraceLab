import type { Attempt, KnowledgeEdge, KnowledgePoint } from '@/types'

export interface PrereqNode {
  kp: KnowledgePoint
  depth: number
  via: string[]
  risk: number
  wrongCount: number
}

export interface PrerequisiteDiagnosis {
  target: KnowledgePoint
  nodes: PrereqNode[]
  root: PrereqNode | null
  rootIsGap: boolean
  chain: KnowledgePoint[]
  confidence: number
  narrative: string
  daysAgo: number
}

/**
 * 沿知识图谱的前置依赖回溯，定位真正的缺失概念。
 * 风险分 = (1 - 掌握度) × 深度权重 + 历史错题加成
 */
export function diagnosePrerequisites(
  targetId: string,
  kps: KnowledgePoint[],
  edges: KnowledgeEdge[],
  attempts: Attempt[] = []
): PrerequisiteDiagnosis | null {
  const kpMap = new Map(kps.map(k => [k.id, k]))
  const target = kpMap.get(targetId)
  if (!target) return null

  const parents = new Map<string, string[]>()
  for (const e of edges) {
    if (e.relation !== 'prerequisite') continue
    const arr = parents.get(e.to) || []
    if (!arr.includes(e.from)) arr.push(e.from)
    parents.set(e.to, arr)
  }

  const nodes: PrereqNode[] = []
  const seen = new Set<string>([targetId])
  let frontier: Array<{ id: string; depth: number; via: string[] }> = [{ id: targetId, depth: 0, via: [targetId] }]

  for (let depth = 1; depth <= 4; depth++) {
    const next: typeof frontier = []
    for (const cur of frontier) {
      for (const pid of parents.get(cur.id) || []) {
        if (seen.has(pid)) continue
        seen.add(pid)
        const kp = kpMap.get(pid)
        if (!kp) continue
        const wrongCount = attempts.filter(a => !a.isCorrect && a.knowledgeId === pid).length
        const risk = (1 - kp.mastery) * (1 + depth * 0.35) + wrongCount * 0.25
        const via = [...cur.via, pid]
        nodes.push({ kp, depth, via, risk, wrongCount })
        next.push({ id: pid, depth, via })
      }
    }
    frontier = next
    if (!frontier.length) break
  }

  if (!nodes.length) {
    return {
      target,
      nodes,
      root: null,
      rootIsGap: false,
      chain: [target],
      confidence: 62,
      narrative: `「${target.name}」是知识图谱中的基础节点，没有更早的前置依赖。这说明缺口就在这个定义本身：先补下面 3 分钟，把概念与边界条件对齐，再回来重做原题。`,
      daysAgo: 0
    }
  }

  const strongAll = nodes.every(n => n.kp.mastery >= 0.7)
  const root = strongAll
    ? [...nodes].sort((a, b) => a.kp.mastery - b.kp.mastery)[0]
    : [...nodes].sort((a, b) => b.risk - a.risk)[0]
  const chain = [...root.via].reverse().map(id => kpMap.get(id)).filter(Boolean) as KnowledgePoint[]

  const rootWrong = attempts
    .filter(a => !a.isCorrect && a.knowledgeId === root.kp.id)
    .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())[0]
  const daysAgo = rootWrong
    ? Math.max(1, Math.round((Date.now() - new Date(rootWrong.createdAt).getTime()) / 86400000))
    : 0

  let narrative: string
  if (strongAll) {
    narrative = `沿前置链回溯，「${target.name}」的前置概念掌握度都在 70% 以上，真正的问题更可能出在当前知识点自身的边界条件或表述上。建议用 60 秒复述它的前提与适用场景，再做一次最小例子验证。`
  } else {
    const depthPhrase = root.depth >= 2 ? `它位于前置链第 ${root.depth} 层，是更早建立的基础。` : ''
    const historyPhrase = daysAgo
      ? `而且这不是今天才出现的问题——你在 ${daysAgo} 天前的相关题目上已经错过一次。`
      : '它是整条前置链上掌握度最低的一环。'
    narrative = `你这次错在「${target.name}」，但顺着前置依赖往回追，最早的断裂点在「${root.kp.name}」（掌握度 ${Math.round(root.kp.mastery * 100)}%）。${depthPhrase}${historyPhrase} 如果这个前置概念不稳，当前知识点的推导就会建立在流沙上。先补 3 分钟，再回来重做原题。`
  }

  const confidence = Math.round(Math.min(96, 76 + (1 - root.kp.mastery) * 18 + root.depth * 2))

  return {
    target,
    nodes: [...nodes].sort((a, b) => a.depth - b.depth),
    root,
    rootIsGap: !strongAll,
    chain,
    confidence,
    narrative,
    daysAgo
  }
}
