import type {
  ChatMessage, Chunk, Citation, DailyStat, Flashcard, KnowledgePoint, Material, Question, QuestionType
} from '@/types'
import { clamp } from '@/utils/format'

const STOP = new Set([
  '的', '了', '是', '在', '和', '与', '及', '或', '有', '无', '为', '对', '从', '到', '把', '被',
  '什么', '怎么', '为什么', '如何', '可以', '一下', '请', '讲', '说说', '这个', '那个', '我们', '你',
  '我', '它', '吗', '呢', '中', '时', '用', '会', '要', '能', '就', '都', '也', '还', '很', '更'
])

const ANALOGY: Record<string, string> = {
  '绪论': '复杂度就像给算法量体温：不关心它具体跑了几毫秒，只关心数据量翻倍时，耗时是按线性、对数还是平方级增长。',
  '线性表': '顺序表像一排连号座位，找第几号一步到位，但中间插队要全体后挪；链表像一张藏宝纸条，顺着线索才能找到下一站，插入却只需改一根线。',
  '栈与队列': '栈像叠盘子，最后放上去的最先拿走；队列像食堂排队，先来先打饭。很多算法的“顺序感”就来自这两个容器。',
  '树': '树像一份家族族谱：每个结点只有一个父亲，遍历就是按不同顺序拜访家族成员。',
  '图': '图像城市地铁网：顶点是站点，边是线路且可能带距离。遍历是“怎么走遍全网”，最短路是“怎么走最快”。',
  '查找': '查找像查字典：有序表可以每次翻到中间缩小一半；散列表则像按拼音直接翻到那一页。',
  '排序': '排序像整理一手扑克：插入排序是逐张插进已整理好的牌，快排是选一张基准牌分两堆，归并是两叠有序牌合成一叠。'
}

const EXAM_FOCUS: Record<string, string> = {
  '绪论': '408 常在选择题中给出代码段让判断复杂度，也会在算法题中要求分析时间与空间复杂度。',
  '线性表': '高频考指针操作顺序、插入删除的移动次数，以及链表算法设计题（反转、找中点、判环）。',
  '栈与队列': '常考出栈序列合法性、循环队列判空判满、表达式转换，属于“边界条件”易错区。',
  '树': '性质计算（n0=n2+1）、遍历序列还原、哈夫曼 WPL 与 AVL 旋转是四大高频点。',
  '图': '选择题考算法流程与复杂度，综合题常要求手算 Dijkstra 表格、Prim/Kruskal 过程或拓扑序列。',
  '查找': '折半查找判定树与比较次数、散列表装填因子与平均查找长度、B 树结点数计算。',
  '排序': '常考某一趟排序后的序列、时间复杂度与稳定性对比，以及建堆过程。'
}

const PITFALL: Record<string, string> = {
  '绪论': '忽略内层循环的 log 因子；递归算法只算时间不算调用栈空间。',
  '线性表': '插入删除时指针断链；顺序表平均移动次数与删除混淆。',
  '栈与队列': '循环队列队满条件写成 rear==front；出栈序列计数忘记卡特兰数。',
  '树': 'n0=n2+1 记反；试图用先序+后序唯一还原二叉树；AVL 旋转方向判断错。',
  '图': '负权边仍用 Dijkstra；Prim 与 Kruskal 适用场景记反；BFS 直接用于带权最短路。',
  '查找': '折半查找比较次数上界写成 log₂n；装填因子与表长关系混淆。',
  '排序': '堆排序建堆 O(n) 误记为 O(n log n)；快排最坏 O(n²) 的条件说不清；稳定性张冠李戴。'
}

export function normalize(text: string) {
  return (text || '')
    .toLowerCase()
    .replace(/[，。！？、；：""''（）【】《》,.!?;:"'()\[\]\s]/g, '')
    .replace(/³/g, '3')
    .replace(/²/g, '2')
    .replace(/ⁿ/g, 'n')
}

export function tokens(text: string): string[] {
  const s = (text || '').toLowerCase()
  const set = new Set<string>()
  const latin = s.match(/[a-z][a-z0-9+#.]*|o\([^)]*\)|n\^?\d/g) || []
  latin.forEach(t => { if (t.length >= 2) set.add(t) })
  const zh = s.match(/[\u4e00-\u9fa5]+/g) || []
  zh.forEach(seg => {
    if (seg.length <= 6) set.add(seg)
    for (let i = 0; i < seg.length - 1; i++) set.add(seg.slice(i, i + 2))
  })
  return [...set].filter(t => !STOP.has(t))
}

export interface RetrievedChunk {
  chunk: Chunk
  material?: Material
  score: number
}

export function retrieve(query: string, chunks: Chunk[], materials: Material[], topK = 4): RetrievedChunk[] {
  const qTokens = tokens(query)
  if (!qTokens.length) return []
  const scored = chunks.map(chunk => {
    const cSet = new Set(tokens(`${chunk.heading} ${chunk.content}`))
    let score = 0
    qTokens.forEach(t => { if (cSet.has(t)) score += t.length >= 2 ? 1.1 : 0.8 })
    if (query.includes(chunk.heading.split('›').pop()?.trim() || '__none__')) score += 2
    score = score / Math.sqrt(cSet.size + 4)
    return { chunk, material: materials.find(m => m.id === chunk.materialId), score }
  }).filter(x => x.score > 0.015)
  scored.sort((a, b) => b.score - a.score)
  return scored.slice(0, topK)
}

export function findKnowledge(query: string, kps: KnowledgePoint[]): { kp?: KnowledgePoint; score: number } {
  const leaves = kps.filter(k => k.level === 3)
  const qTokens = new Set(tokens(query))
  let best: KnowledgePoint | undefined
  let bestScore = 0
  for (const kp of leaves) {
    let score = 0
    if (query.includes(kp.name)) score += 6
    const kpTokens = tokens(`${kp.name} ${kp.summary}`)
    kpTokens.forEach(t => { if (qTokens.has(t)) score += t.length >= 2 ? 1 : 0.5 })
    score = score / Math.sqrt(kpTokens.length + 6)
    if (score > bestScore) { bestScore = score; best = kp }
  }
  return { kp: best, score: bestScore }
}

function topSentences(chunk: Chunk, query: string, kpName: string, limit = 2) {
  const parts = chunk.content.split(/(?<=[。；])/).map(s => s.trim()).filter(Boolean)
  const qt = new Set([...tokens(query), ...tokens(kpName)])
  return parts
    .map(s => {
      const st = tokens(s)
      const hit = st.filter(t => qt.has(t)).length
      return { s, score: hit / Math.sqrt(st.length + 3) }
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map(x => x.s)
}

export interface TutorResult {
  content: string
  citations: Citation[]
  followups: string[]
  kpId?: string
  model: string
}

export function generateTutorReply(
  query: string,
  opts: {
    kps: KnowledgePoint[]
    chunks: Chunk[]
    materials: Material[]
    depth: 1 | 2 | 3
    socratic: boolean
  }
): TutorResult {
  const { kps, chunks, materials, depth, socratic } = opts
  const found = findKnowledge(query, kps)
  const retrieved = retrieve(query, chunks, materials, 4)
  const relatedChunks = found.kp
    ? retrieved.filter(r => r.chunk.kpIds.includes(found.kp!.id))
    : retrieved

  const citations: Citation[] = []
  const cite = (chunk: Chunk, quote: string) => {
    let idx = citations.findIndex(c => c.chunkId === chunk.id)
    if (idx < 0) {
      const material = materials.find(m => m.id === chunk.materialId)
      citations.push({
        chunkId: chunk.id,
        materialId: chunk.materialId,
        materialTitle: material?.title || '未知资料',
        page: chunk.page,
        heading: chunk.heading,
        quote: quote.length > 150 ? `${quote.slice(0, 150)}…` : quote
      })
      idx = citations.length - 1
    }
    return idx + 1
  }

  if (!found.kp || (retrieved.length === 0 && found.score < 0.06)) {
    const suggestions = [...kps]
      .filter(k => k.level === 3)
      .sort((a, b) => a.mastery - b.mastery)
      .slice(0, 3)
      .map(k => `「${k.name}」`)
      .join('、')
    return {
      content: `这个问题在你的 4 份资料中没有找到足够依据，我不会凭空补全。\n\n你可以换个问法，或者先从这些已定位的薄弱点切入：${suggestions}。\n\n也可以直接说「讲讲 ${kps.find(k => k.id === found.kp?.id)?.name || '最短路径'}」，我会把讲解限制在你上传的资料范围内，并标注页码。`,
      citations: [],
      followups: ['从最薄弱的知识点开始讲', '展示我今天的复习队列', '帮我生成一份图论专项练习'],
      model: 'LearnFlow-Local-7B'
    }
  }

  const kp = found.kp
  const chapter = kp.chapter
  const analogy = ANALOGY[chapter] || '先抓住它解决的问题，再记住关键步骤与边界条件。'
  const examFocus = EXAM_FOCUS[chapter] || '常以概念辨析与复杂度分析的形式出现。'
  const pitfall = PITFALL[chapter] || '注意边界条件与前提假设。'
  const sentences: Array<{ text: string; index: number }> = []

  relatedChunks.slice(0, depth === 1 ? 1 : 3).forEach(({ chunk }, i) => {
    const picks = topSentences(chunk, query, kp.name, i === 0 ? 2 : 1)
    picks.forEach(s => {
      if (!sentences.some(x => x.text === s)) {
        sentences.push({ text: s, index: cite(chunk, s) })
      }
    })
  })

  if (!sentences.length && relatedChunks[0]) {
    const s = relatedChunks[0].chunk.content.slice(0, 120)
    sentences.push({ text: s, index: cite(relatedChunks[0].chunk, s) })
  }

  if (socratic) {
    const content = `先不急着看结论。围绕「${kp.name}」，请你先回答我两个问题：\n\n1. 如果不用它，你会怎样解决同一个问题？它不可替代的地方是什么？\n2. 它的前提条件是什么？把前提改掉（例如换一种数据结构、加入负权边）会发生什么？\n\n**一点提示**\n${sentences[0]?.text || kp.summary} [${sentences[0]?.index || 1}]\n\n你可以用自己的话回答，我会对照采分点指出缺口，而不是直接给答案。`
    return {
      content,
      citations,
      followups: [`我试着回答一下`, `直接给我完整讲解`, `给我一道「${kp.name}」的题`],
      kpId: kp.id,
      model: 'LearnFlow-Local-7B · Socratic'
    }
  }

  const body = sentences.map(s => `- ${s.text} [${s.index}]`).join('\n')

  let content = `**一句话结论**\n${kp.summary}\n\n`
  if (depth === 1) {
    content += `**先建立直觉**\n${analogy}\n\n**从资料里看关键依据**\n${body}\n\n**先记住这一句**\n${sentences[0]?.text || kp.summary} [${sentences[0]?.index || 1}]`
  } else if (depth === 2) {
    content += `**它解决什么问题**\n${analogy}\n\n**资料中的关键依据**\n${body}\n\n**要点拆解**\n1. 先确认前提与适用条件，再记操作步骤；\n2. 用复杂度与边界条件检验自己是否真正理解；\n3. 把结论回填到知识图谱，掌握度会随作答更新。\n\n**易错提醒**\n${pitfall}`
  } else {
    content += `**冲刺视角：它在 408 里怎么考**\n${examFocus}\n\n**资料中的关键依据**\n${body}\n\n**高频结论**\n- 复杂度、适用条件与反例是选择题的三个抓手；\n- 综合题要能写出过程表或算法伪代码，而不只是背结论；\n- 与前置知识点串联记忆，例如「图的遍历 → 最短路径 → 拓扑排序」。\n\n**易错提醒**\n${pitfall}\n\n**下一步建议**\n你现在「${kp.name}」的掌握度是 ${(kp.mastery * 100).toFixed(0)}%，建议先做 3 道自适应题，再回到这里用费曼口述复述一遍。`
  }

  return {
    content,
    citations,
    followups: [
      `用生活类比再讲一遍「${kp.name}」`,
      `「${kp.name}」在 408 真题里怎么考？`,
      `给我出一道「${kp.name}」的题`
    ],
    kpId: kp.id,
    model: 'LearnFlow-Local-7B'
  }
}

export function makeAssistantMessage(result: TutorResult, depth: 1 | 2 | 3): ChatMessage {
  return {
    id: `m-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    role: 'assistant',
    agent: 'tutor',
    depth,
    createdAt: new Date().toISOString(),
    content: result.content,
    citations: result.citations,
    followups: result.followups,
    model: result.model
  }
}

export function gradeAnswer(question: Question, raw: string) {
  const answer = (raw || '').trim()
  const expected = String(question.answer || '').trim()

  if (!answer) {
    return {
      score: 0, isCorrect: false, hitPoints: [] as string[], missingPoints: question.scoringPoints,
      comment: '未作答。建议先回到知识点，用一句话写下你的理解。', wrongReason: '未作答'
    }
  }

  if (question.type === 'single' || question.type === 'multiple') {
    const ok = normalize(answer) === normalize(expected)
    return {
      score: ok ? 100 : 0,
      isCorrect: ok,
      hitPoints: ok ? question.scoringPoints : [],
      missingPoints: ok ? [] : question.scoringPoints,
      comment: ok ? '答案正确，概念掌握稳定。' : `正确答案是 ${expected}。${question.analysis}`,
      wrongReason: ok ? '' : (question.type === 'single' ? '概念混淆' : '要点遗漏')
    }
  }

  if (question.type === 'blank') {
    const na = normalize(answer)
    const ne = normalize(expected)
    const ok = na === ne || na.includes(ne) || (ne.length <= 3 && na.replace(/[^a-z0-9]/g, '') === ne.replace(/[^a-z0-9]/g, ''))
    return {
      score: ok ? 100 : 0,
      isCorrect: ok,
      hitPoints: ok ? question.scoringPoints : [],
      missingPoints: ok ? [] : question.scoringPoints,
      comment: ok ? '填空正确。' : `参考答案：${expected}。${question.analysis}`,
      wrongReason: ok ? '' : '计算失误'
    }
  }

  const ansNorm = normalize(answer)
  const hitPoints: string[] = []
  const missingPoints: string[] = []
  question.scoringPoints.forEach(point => {
    const p = normalize(point)
    const lead = p.replace(/^(若|在|用|对|将|把)/, '').slice(0, 2)
    let hit = ansNorm.includes(p)
    if (!hit && lead.length === 2 && ansNorm.includes(lead)) hit = true
    if (!hit) {
      const pt = tokens(point).filter(t => t.length >= 2)
      if (pt.length) {
        const cover = pt.filter(t => ansNorm.includes(t)).length / pt.length
        if (cover >= 0.5) hit = true
        else if (ansNorm.length >= 30 && cover >= 0.22) hit = true
      }
    }
    if (hit) hitPoints.push(point)
    else missingPoints.push(point)
  })

  const ratio = question.scoringPoints.length ? hitPoints.length / question.scoringPoints.length : 0
  const score = Math.round(ratio * 100)
  const isCorrect = score >= 60
  let comment = ''
  if (score === 100) comment = '采分点全部命中，表述准确，可以进入下一难度。'
  else if (score >= 60) comment = `命中 ${hitPoints.length}/${question.scoringPoints.length} 个采分点，主要缺口：${missingPoints.join('；')}。`
  else if (score > 0) comment = `仅覆盖 ${hitPoints.length}/${question.scoringPoints.length} 个采分点，建议对照解析补齐后再答一次。`
  else comment = `未检测到有效采分点。参考解析：${question.analysis}`

  return {
    score,
    isCorrect,
    hitPoints,
    missingPoints,
    comment,
    wrongReason: score === 100 ? '' : score < 40 ? '概念缺失' : score < 80 ? '要点不全' : '表达不完整'
  }
}

export function buildInsight(kps: KnowledgePoint[], cards: Flashcard[], stats: DailyStat[]) {
  const weakest = [...kps].filter(k => k.level === 3).sort((a, b) => a.mastery - b.mastery).slice(0, 3)
  const dueCount = cards.filter(c => new Date(c.dueAt).getTime() <= Date.now()).length
  const yesterday = stats[stats.length - 2]
  const today = stats[stats.length - 1]
  const delta = today && yesterday ? today.studyMinutes - yesterday.studyMinutes : 0
  const names = weakest.map(k => `「${k.name}」`).join('、')

  return {
    title: '教练 Agent · 今日调度建议',
    tag: '状态驱动',
    body: `你的薄弱区集中在 ${names}，其中「${weakest[0]?.name}」掌握度仅 ${((weakest[0]?.mastery || 0) * 100).toFixed(0)}%。今天有 ${dueCount} 张闪卡到期，建议先做 12 分钟复习唤醒记忆，再进入 25 分钟精读，最后用 5 道题验证。昨日学习 ${yesterday?.studyMinutes || 0} 分钟，${delta >= 0 ? '今天可以保持节奏' : '今天建议适度加量'}。`,
    actions: [
      { label: '开始今日 90 分钟', to: '/plan' },
      { label: '复习到期闪卡', to: '/memory' },
      { label: '攻克最薄弱点', to: '/quiz' }
    ],
    weakest,
    dueCount
  }
}

export function buildWeeklyNarrative(
  stats: DailyStat[], kps: KnowledgePoint[], attempts: Array<{ isCorrect: boolean; createdAt: string; knowledgeId: string }>
) {
  const last7 = stats.slice(-7)
  const totalMinutes = last7.reduce((s, d) => s + d.studyMinutes, 0)
  const totalQuestions = last7.reduce((s, d) => s + d.questionCount, 0)
  const avg = Math.round(totalMinutes / Math.max(1, last7.length))
  const weak = [...kps].filter(k => k.level === 3).sort((a, b) => a.mastery - b.mastery).slice(0, 3)
  const recent = attempts.slice(-10)
  const correct = recent.filter(a => a.isCorrect).length
  const rate = recent.length ? Math.round((correct / recent.length) * 100) : 0
  const delta = last7.reduce((s, d) => s + d.masteryDelta, 0)

  return {
    totalMinutes,
    avg,
    totalQuestions,
    rate,
    delta,
    weak,
    narrative: `本周你投入了 **${Math.floor(totalMinutes / 60)} 小时 ${totalMinutes % 60} 分钟**，完成 **${totalQuestions} 道题**，最近 10 次作答正确率 **${rate}%**，整体掌握度提升 **${delta.toFixed(1)} 个百分点**。\n\n投入最稳定的两天是周三与周六，均超过 100 分钟；周四出现明显掉量，但当天任务被自动顺延，没有造成计划崩塌。\n\n薄弱点从「图的存储」迁移到了更靠后的 **最短路径、拓扑排序、堆排序** —— 这说明基础层正在变厚，难点开始暴露，属于健康的进步信号。\n\n下周三件事：① 用 2 个番茄钟手算 3 遍 Dijkstra 表格；② 把「Prim vs Kruskal」做成对比卡；③ 完成一次 45 分钟图论综合模考。`
  }
}

export function generateOnePage(chapterName: string, kps: KnowledgePoint[], chunks: Chunk[], materials: Material[]) {
  const chapterKps = kps.filter(k => k.level === 3 && k.chapter === chapterName)
  const relevant = chunks.filter(c => c.kpIds.some(id => chapterKps.some(k => k.id === id)))
  const lines: string[] = []
  lines.push(`# ${chapterName} · 一页纸`)
  lines.push('')
  lines.push(`> 由 LearnFlow 复盘 Agent 基于 ${relevant.length} 条资料切片生成，掌握度 ${(chapterKps.reduce((s, k) => s + k.mastery, 0) / Math.max(1, chapterKps.length) * 100).toFixed(0)}%。`)
  lines.push('')
  lines.push('## 核心结论')
  chapterKps.forEach(k => {
    lines.push(`- **${k.name}**：${k.summary}`)
  })
  lines.push('')
  lines.push('## 必须记住的细节')
  relevant.slice(0, 5).forEach(c => {
    const m = materials.find(x => x.id === c.materialId)
    const first = c.content.split('。')[0]
    lines.push(`- ${first}。\n  - 出处：${m?.title || '资料'} P${c.page}`)
  })
  lines.push('')
  lines.push('## 自测清单')
  chapterKps.forEach(k => {
    lines.push(`- [ ] 能否不看资料，用 60 秒讲清「${k.name}」的适用条件与复杂度？`)
  })
  lines.push('')
  lines.push('## 易错提醒')
  lines.push(PITFALL[chapterName] || '注意边界条件与前提假设。')
  return lines.join('\n')
}

export function buildMindmap(root: KnowledgePoint, all: KnowledgePoint[]) {
  const build = (node: KnowledgePoint): any => {
    const children = all.filter(k => k.parentId === node.id)
    return {
      name: node.name,
      value: Number((node.mastery * 100).toFixed(0)),
      itemStyle: { color: masteryColor(node.mastery) },
      children: children.length ? children.map(build) : undefined
    }
  }
  return build(root)
}

export function masteryColor(m: number) {
  if (m >= 0.75) return '#2dd4bf'
  if (m >= 0.5) return '#22d3ee'
  if (m >= 0.3) return '#fbbf24'
  return '#fb7185'
}

export function masteryLabel(m: number) {
  if (m >= 0.75) return '已掌握'
  if (m >= 0.5) return '巩固中'
  if (m >= 0.3) return '薄弱'
  return '待攻克'
}

export function questionTypeLabel(t: QuestionType) {
  return ({ single: '单选', multiple: '多选', blank: '填空', short: '简答' } as Record<QuestionType, string>)[t]
}

export function pickQuestions(
  bank: Question[], knowledgeId: string | undefined, allKps: KnowledgePoint[], count = 5
) {
  const chapter = knowledgeId ? allKps.find(k => k.id === knowledgeId)?.parentId : undefined
  const sameChapter = allKps.filter(k => k.parentId === chapter).map(k => k.id)
  const primary = bank.filter(q => q.knowledgeId === knowledgeId)
  const secondary = bank.filter(q => sameChapter.includes(q.knowledgeId) && q.knowledgeId !== knowledgeId)
  const rest = bank.filter(q => !primary.includes(q) && !secondary.includes(q))
  const merged = [...primary, ...secondary, ...rest]
  const seen = new Set<string>()
  const out: Question[] = []
  for (const q of merged) {
    if (seen.has(q.id)) continue
    seen.add(q.id)
    out.push(q)
    if (out.length >= count) break
  }
  return out
}

export function summarizeMastery(kps: KnowledgePoint[], chapterName: string) {
  const arr = kps.filter(k => k.level === 3 && k.chapter === chapterName)
  if (!arr.length) return 0
  return arr.reduce((s, k) => s + k.mastery, 0) / arr.length
}
