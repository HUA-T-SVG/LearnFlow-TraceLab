export type QuestionType = 'single' | 'multiple' | 'blank' | 'short'
export type AgentKind = 'tutor' | 'assessor' | 'reviewer' | 'planner' | 'parser'
export type ParseStatus = 0 | 1 | 2 | 3

export interface Profile {
  name: string
  avatar: string
  school: string
  target: string
  examDate: string
  dailyMinutes: number
  level: 1 | 2 | 3
  streak: number
  joinedAt: string
  totalDays: number
}

export interface Subject {
  id: string
  name: string
  short: string
  color: string
  examWeight: number
}

export interface KnowledgePoint {
  id: string
  name: string
  parentId: string
  level: 1 | 2 | 3
  chapter: string
  summary: string
  difficulty: number
  mastery: number
  importance: number
  pages: number[]
}

export interface KnowledgeEdge {
  from: string
  to: string
  relation: 'prerequisite' | 'contains' | 'parallel' | 'contrast'
}

export interface Material {
  id: string
  subjectId: string
  title: string
  type: 'pdf' | 'docx' | 'pptx' | 'md' | 'img' | 'video' | 'url'
  author: string
  size: string
  pages: number
  parseStatus: ParseStatus
  progress: number
  chunkCount: number
  tags: string[]
  uploadedAt: string
}

export interface Chunk {
  id: string
  materialId: string
  page: number
  pageTo?: number
  heading: string
  content: string
  kpIds: string[]
}

export interface QuestionOption {
  label: string
  content: string
}

export interface Question {
  id: string
  knowledgeId: string
  type: QuestionType
  stem: string
  options?: QuestionOption[]
  answer: string
  analysis: string
  scoringPoints: string[]
  difficulty: number
  bloom: number
  source: 'ai' | 'real' | 'user'
}

export interface Attempt {
  id: string
  questionId: string
  knowledgeId: string
  userAnswer: string
  score: number
  isCorrect: boolean
  spendSeconds: number
  comment: string
  hitPoints: string[]
  missingPoints: string[]
  wrongReason: string
  scene: 'practice' | 'exam' | 'review'
  createdAt: string
}

export interface Flashcard {
  id: string
  knowledgeId: string
  front: string
  back: string
  sourceType: 'attempt' | 'material' | 'manual'
  state: 0 | 1 | 2 | 3
  stability: number
  difficulty: number
  reps: number
  lapses: number
  dueAt: string
  lastReviewAt?: string
}

export interface ReviewLog {
  id: string
  cardId: string
  rating: 1 | 2 | 3 | 4
  prevInterval: number
  nextInterval: number
  stability: number
  elapsedDays: number
  reviewedAt: string
}

export interface StudyPlan {
  id: string
  title: string
  goal: string
  startDate: string
  endDate: string
  dailyMinutes: number
  progress: number
  status: 0 | 1 | 2 | 3
  generatedBy: 'ai' | 'manual'
}

export interface PlanTask {
  id: string
  date: string
  type: 'read' | 'practice' | 'review' | 'output'
  title: string
  kpId?: string
  estMinutes: number
  actualMinutes: number
  status: 0 | 1 | 2 | 3
  sortNo: number
}

export interface DailyStat {
  date: string
  studyMinutes: number
  questionCount: number
  correctCount: number
  reviewCount: number
  masteryDelta: number
  streak: number
}

export interface Citation {
  chunkId: string
  materialId: string
  materialTitle: string
  page: number
  heading: string
  quote: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  followups?: string[]
  createdAt: string
  agent?: AgentKind
  depth?: 1 | 2 | 3
  streaming?: boolean
  model?: string
}

export interface GroupMember {
  id: string
  name: string
  avatar: string
  streak: number
  todayMinutes: number
  mastery: number
  isMe?: boolean
  status: string
}

export interface AiUsage {
  tokensIn: number
  tokensOut: number
  costYuan: number
  cacheHitRate: number
  calls: number
}

export interface AppSettings {
  engine: 'local' | 'cloud'
  apiBase: string
  apiKey: string
  model: string
  sound: boolean
}

export interface QuizResult {
  attempt: Attempt
  question: Question
}

export interface ReviewPreview {
  rating: 1 | 2 | 3 | 4
  label: string
  interval: number
  dueAt: string
}
