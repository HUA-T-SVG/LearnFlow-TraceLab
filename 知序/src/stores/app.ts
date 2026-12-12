import { computed, reactive, watch } from 'vue'
import { defineStore } from 'pinia'
import type {
  AiUsage, AppSettings, Attempt, ChatMessage, Chunk, DailyStat, Flashcard, GroupMember,
  KnowledgeEdge, KnowledgePoint, Material, PlanTask, Profile, Question, ReviewLog, StudyPlan, Subject
} from '@/types'
import {
  createAttemptSeed, createDailyStats, createFlashcards, createMessages, createPlan, createProfile,
  createReviewLogs, createTasks, defaultSettings, groupMembers, initialUsage, knowledgeEdges,
  knowledgePoints, materials as seedMaterials, questions as seedQuestions, subject as seedSubject, chunks as seedChunks
} from '@/data/seed'
import { generateTutorReply, gradeAnswer, makeAssistantMessage } from '@/engine/localAi'
import { applyReview, dueCards as pickDue } from '@/engine/fsrs'
import { clamp, todayISO } from '@/utils/format'

interface AppDb {
  version: number
  profile: Profile
  subject: Subject
  kps: KnowledgePoint[]
  edges: KnowledgeEdge[]
  materials: Material[]
  chunks: Chunk[]
  questions: Question[]
  attempts: Attempt[]
  flashcards: Flashcard[]
  reviewLogs: ReviewLog[]
  tasks: PlanTask[]
  plan: StudyPlan
  dailyStats: DailyStat[]
  messages: ChatMessage[]
  group: GroupMember[]
  settings: AppSettings
  usage: AiUsage
}

const STORAGE_KEY = 'learnflow.db.v1'

function createDb(): AppDb {
  const profile = createProfile()
  return {
    version: 1,
    profile,
    subject: seedSubject,
    kps: JSON.parse(JSON.stringify(knowledgePoints)),
    edges: JSON.parse(JSON.stringify(knowledgeEdges)),
    materials: JSON.parse(JSON.stringify(seedMaterials)),
    chunks: JSON.parse(JSON.stringify(seedChunks)),
    questions: JSON.parse(JSON.stringify(seedQuestions)),
    attempts: createAttemptSeed(),
    flashcards: createFlashcards(),
    reviewLogs: createReviewLogs(),
    tasks: createTasks(),
    plan: createPlan(),
    dailyStats: createDailyStats(),
    messages: createMessages(profile.name),
    group: JSON.parse(JSON.stringify(groupMembers)),
    settings: { ...defaultSettings },
    usage: { ...initialUsage }
  }
}

function mergeNew<T extends { id: string }>(list: T[], seeds: T[]) {
  const ids = new Set(list.map(item => item.id))
  seeds.forEach(seed => {
    if (!ids.has(seed.id)) {
      list.push(JSON.parse(JSON.stringify(seed)) as T)
      ids.add(seed.id)
    }
  })
}

function loadDb(): AppDb {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as AppDb
      if (parsed && parsed.version === 1 && Array.isArray(parsed.kps) && parsed.kps.length) {
        parsed.settings = { ...defaultSettings, ...(parsed.settings || {}) }
        // 增量补齐知识图谱新增的前置依赖，保留已有学习进度
        if (Array.isArray(parsed.edges)) {
          const keys = new Set(parsed.edges.map(e => `${e.relation}:${e.from}->${e.to}`))
          knowledgeEdges.forEach(e => {
            const key = `${e.relation}:${e.from}->${e.to}`
            if (!keys.has(key)) {
              parsed.edges.push({ ...e })
              keys.add(key)
            }
          })
        }
        // 增量导入新增知识点、题目、切片与闪卡，不覆盖已有进度
        mergeNew(parsed.kps, knowledgePoints)
        mergeNew(parsed.questions, seedQuestions)
        mergeNew(parsed.chunks, seedChunks)
        mergeNew(parsed.flashcards, createFlashcards())
        return parsed
      }
    }
  } catch (e) {
    console.warn('load db failed', e)
  }
  return createDb()
}

export const useAppStore = defineStore('app', () => {
  const db = reactive<AppDb>(loadDb())
  const streamingId = reactive<{ value: string }>({ value: '' })

  watch(db, () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(db))
    } catch (e) {
      console.warn('persist failed', e)
    }
  }, { deep: true })

  const today = todayISO()
  const chapters = computed(() => db.kps.filter(k => k.level === 1))
  const leaves = computed(() => db.kps.filter(k => k.level === 3))
  const todayTasks = computed(() => db.tasks.filter(t => t.date === today).sort((a, b) => a.sortNo - b.sortNo))
  const dueList = computed(() => pickDue(db.flashcards))
  const overallMastery = computed(() => {
    if (!leaves.value.length) return 0
    return leaves.value.reduce((s, k) => s + k.mastery, 0) / leaves.value.length
  })
  const weakKps = computed(() => [...leaves.value].sort((a, b) => a.mastery - b.mastery).slice(0, 6))
  const chapterMastery = computed(() => chapters.value.map(c => ({
    ...c,
    avg: (() => {
      const arr = leaves.value.filter(k => k.parentId === c.id)
      return arr.length ? arr.reduce((s, k) => s + k.mastery, 0) / arr.length : 0
    })(),
    count: leaves.value.filter(k => k.parentId === c.id).length,
    weak: leaves.value.filter(k => k.parentId === c.id && k.mastery < 0.5).length
  })))
  const todayStat = computed(() => db.dailyStats.find(d => d.date === today) || null)
  const last14 = computed(() => db.dailyStats.slice(-14))
  const dueCount = computed(() => dueList.value.length)
  const kpMap = computed(() => {
    const map: Record<string, KnowledgePoint> = {}
    db.kps.forEach(k => { map[k.id] = k })
    return map
  })

  function kp(id: string) {
    return kpMap.value[id]
  }

  function material(id: string) {
    return db.materials.find(m => m.id === id)
  }

  function ensureTodayStat(): DailyStat {
    let s = db.dailyStats.find(d => d.date === today)
    if (!s) {
      s = { date: today, studyMinutes: 0, questionCount: 0, correctCount: 0, reviewCount: 0, masteryDelta: 0, streak: db.profile.streak }
      db.dailyStats.push(s)
    }
    return s
  }

  function addStudyMinutes(minutes: number) {
    const s = ensureTodayStat()
    s.studyMinutes += Math.max(0, Math.round(minutes))
  }

  function updateTask(id: string, status: 0 | 1 | 2 | 3, actualMinutes?: number) {
    const task = db.tasks.find(t => t.id === id)
    if (!task) return
    task.status = status
    if (status === 1) {
      task.actualMinutes = actualMinutes ?? (task.actualMinutes || task.estMinutes)
      addStudyMinutes(task.actualMinutes)
    }
    const all = db.tasks.filter(t => t.date === task.date)
    const done = all.filter(t => t.status === 1).length
    db.plan.progress = Number((done / Math.max(1, all.length) * 0.1 + 0.6).toFixed(2))
  }

  function updateMastery(kpId: string, score: number) {
    const p = db.kps.find(k => k.id === kpId)
    if (!p) return
    const target = clamp(score / 100, 0, 1)
    const before = p.mastery
    p.mastery = Number(clamp(p.mastery * 0.72 + target * 0.28, 0.02, 0.99).toFixed(2))
    const s = ensureTodayStat()
    s.masteryDelta = Number((s.masteryDelta + Math.max(0, p.mastery - before) * 100).toFixed(2))
  }

  function submitAnswer(question: Question, userAnswer: string, scene: Attempt['scene'] = 'practice', spendSeconds = 30) {
    const grade = gradeAnswer(question, userAnswer)
    const attempt: Attempt = {
      id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
      questionId: question.id,
      knowledgeId: question.knowledgeId,
      userAnswer,
      score: grade.score,
      isCorrect: grade.isCorrect,
      spendSeconds,
      comment: grade.comment,
      hitPoints: grade.hitPoints,
      missingPoints: grade.missingPoints,
      wrongReason: grade.wrongReason,
      scene,
      createdAt: new Date().toISOString()
    }
    db.attempts.unshift(attempt)
    updateMastery(question.knowledgeId, grade.score)
    const s = ensureTodayStat()
    s.questionCount += 1
    if (grade.isCorrect) s.correctCount += 1
    s.studyMinutes += Math.max(1, Math.round(spendSeconds / 60))
    if (!grade.isCorrect) {
      const exists = db.flashcards.some(f => f.knowledgeId === question.knowledgeId && f.front.includes(question.stem.slice(0, 12)))
      if (!exists) {
        db.flashcards.unshift({
          id: `f-${Date.now()}`,
          knowledgeId: question.knowledgeId,
          front: question.stem.length > 60 ? `${question.stem.slice(0, 60)}…` : question.stem,
          back: `${question.answer}\n\n${question.analysis}`,
          sourceType: 'attempt',
          state: 0,
          stability: 0,
          difficulty: 5,
          reps: 0,
          lapses: 0,
          dueAt: new Date().toISOString()
        })
      }
    }
    return { attempt, question, grade }
  }

  function reviewCard(cardId: string, rating: 1 | 2 | 3 | 4, compression = 1) {
    const idx = db.flashcards.findIndex(f => f.id === cardId)
    if (idx < 0) return null
    const { card, log } = applyReview(db.flashcards[idx], rating, new Date(), compression)
    db.flashcards[idx] = card
    db.reviewLogs.push(log)
    const s = ensureTodayStat()
    s.reviewCount += 1
    s.studyMinutes += 1
    const kpItem = db.kps.find(k => k.id === card.knowledgeId)
    if (kpItem) {
      const delta = rating >= 3 ? 0.02 : -0.01
      kpItem.mastery = Number(clamp(kpItem.mastery + delta, 0.02, 0.99).toFixed(2))
    }
    return { card, log, preview: null }
  }

  function addCardFromKp(kpId: string) {
    const k = kp(kpId)
    if (!k) return
    const exists = db.flashcards.some(f => f.knowledgeId === kpId && f.sourceType === 'manual')
    if (exists) return
    db.flashcards.unshift({
      id: `f-${Date.now()}`,
      knowledgeId: kpId,
      front: `用一句话解释「${k.name}」，并说出它的时间复杂度或适用条件。`,
      back: k.summary,
      sourceType: 'manual',
      state: 0,
      stability: 0,
      difficulty: 5,
      reps: 0,
      lapses: 0,
      dueAt: new Date().toISOString()
    })
  }

  function sendTutorMessage(content: string, depth: 1 | 2 | 3, socratic: boolean) {
    const userMsg: ChatMessage = {
      id: `m-${Date.now()}`,
      role: 'user',
      content,
      createdAt: new Date().toISOString(),
      depth
    }
    db.messages.push(userMsg)
    const result = generateTutorReply(content, {
      kps: db.kps,
      chunks: db.chunks,
      materials: db.materials,
      depth,
      socratic
    })
    const assistant = makeAssistantMessage(result, depth)
    db.messages.push(assistant)
    db.usage.calls += 1
    db.usage.tokensIn += 820 + Math.round(content.length * 3)
    db.usage.tokensOut += Math.round(result.content.length * 2)
    db.usage.costYuan = Number((db.usage.costYuan + 0.0016).toFixed(4))
    return assistant
  }

  function clearMessages() {
    db.messages = createMessages(db.profile.name)
  }

  function updateProfile(patch: Partial<Profile>) {
    Object.assign(db.profile, patch)
  }

  function updateSettings(patch: Partial<AppSettings>) {
    Object.assign(db.settings, patch)
  }

  function addMaterialSimulated(name: string, type: Material['type'], pages: number) {
    const id = `m-${Date.now()}`
    const mat: Material = {
      id,
      subjectId: db.subject.id,
      title: name,
      type,
      author: '本地上传',
      size: `${(Math.random() * 12 + 1).toFixed(1)} MB`,
      pages,
      parseStatus: 1,
      progress: 6,
      chunkCount: 0,
      tags: ['解析中'],
      uploadedAt: today
    }
    db.materials.unshift(mat)
    return mat
  }

  function advanceParse(id: string, progress: number) {
    const mat = db.materials.find(m => m.id === id)
    if (!mat) return
    mat.progress = progress
    if (progress >= 100) {
      mat.parseStatus = 2
      mat.chunkCount = Math.max(12, Math.round(mat.pages * 1.2))
      mat.tags = ['已解析', '已向量化']
    }
  }

  function updateTaskDate(id: string, date: string) {
    const t = db.tasks.find(x => x.id === id)
    if (t) t.date = date
  }

  function regeneratePlan() {
    db.tasks = db.tasks.filter(t => !(t.date === today && t.id.startsWith('t-gen-')))
    const weak = [...leaves.value].sort((a, b) => a.mastery - b.mastery).slice(0, 5)
    const newTasks: PlanTask[] = weak.map((k, i) => ({
      id: `t-gen-${Date.now()}-${i}`,
      date: today,
      type: i % 2 === 0 ? 'read' : 'practice',
      title: i % 2 === 0 ? `精读「${k.name}」并标注前置依赖` : `「${k.name}」自适应练习 5 题`,
      kpId: k.id,
      estMinutes: i % 2 === 0 ? 20 : 25,
      actualMinutes: 0,
      status: 0,
      sortNo: 10 + i
    }))
    db.tasks.push(...newTasks)
    db.plan.generatedBy = 'ai'
  }

  function addAiUsage(cost = 0.002) {
    db.usage.calls += 1
    db.usage.costYuan = Number((db.usage.costYuan + cost).toFixed(4))
  }

  function resetDemo() {
    localStorage.removeItem(STORAGE_KEY)
    const fresh = createDb()
    Object.keys(db).forEach(k => { delete (db as any)[k] })
    Object.assign(db, fresh)
  }

  return {
    db,
    today,
    chapters,
    leaves,
    todayTasks,
    dueList,
    dueCount,
    overallMastery,
    weakKps,
    chapterMastery,
    todayStat,
    last14,
    kpMap,
    kp,
    material,
    addStudyMinutes,
    updateTask,
    updateMastery,
    submitAnswer,
    reviewCard,
    addCardFromKp,
    sendTutorMessage,
    clearMessages,
    updateProfile,
    updateSettings,
    addMaterialSimulated,
    advanceParse,
    updateTaskDate,
    regeneratePlan,
    addAiUsage,
    resetDemo
  }
})
