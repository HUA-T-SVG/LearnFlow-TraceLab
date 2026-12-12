import type { Flashcard, ReviewPreview } from '@/types'
import { clamp } from '@/utils/format'

const DAY = 86400000

const ratingLabels = ['忘记', '困难', '一般', '简单'] as const

export function previewSchedule(card: Flashcard, now = new Date(), compression = 1): ReviewPreview[] {
  const base = card.reps === 0
    ? [1, 1, 3, 6]
    : [
        Math.max(1, Math.round(card.stability * 0.45)),
        Math.max(1, Math.round(card.stability * 1.15)),
        Math.max(2, Math.round(card.stability * 1.9)),
        Math.max(3, Math.round(card.stability * 2.9))
      ]
  return base.map((interval, i) => {
    const adjusted = clamp(Math.round(interval * compression), 1, 365)
    return {
      rating: (i + 1) as 1 | 2 | 3 | 4,
      label: ratingLabels[i],
      interval: adjusted,
      dueAt: new Date(now.getTime() + adjusted * DAY).toISOString()
    }
  })
}

export function applyReview(card: Flashcard, rating: 1 | 2 | 3 | 4, now = new Date(), compression = 1) {
  const preview = previewSchedule(card, now, compression).find(p => p.rating === rating)!
  const next = { ...card }
  const elapsedDays = card.lastReviewAt
    ? Math.max(0, Math.round((now.getTime() - new Date(card.lastReviewAt).getTime()) / DAY))
    : 0

  next.reps = card.reps + 1
  next.lastReviewAt = now.toISOString()
  next.dueAt = preview.dueAt

  if (rating === 1) {
    next.lapses = card.lapses + 1
    next.state = 3
    next.stability = Math.max(0.5, Number((card.stability * 0.45).toFixed(3)))
    next.difficulty = clamp(Number((card.difficulty + 0.35).toFixed(3)), 1, 10)
  } else {
    const grow = rating === 2 ? 0.9 : rating === 3 ? 1.35 : 1.9
    next.state = 2
    next.stability = Number((Math.max(1, card.stability) * grow).toFixed(3))
    next.difficulty = clamp(Number((card.difficulty + (rating === 2 ? 0.15 : rating === 4 ? -0.2 : -0.05)).toFixed(3)), 1, 10)
  }

  return {
    card: next,
    log: {
      id: `r-${Date.now()}`,
      cardId: card.id,
      rating,
      prevInterval: card.reps === 0 ? 0 : Math.max(1, Math.round(card.stability)),
      nextInterval: preview.interval,
      stability: next.stability,
      elapsedDays,
      reviewedAt: now.toISOString()
    }
  }
}

export function retentionRate(cards: Flashcard[], logs: Array<{ rating: number }>) {
  if (!logs.length) return 0.86
  const good = logs.filter(l => l.rating >= 3).length
  return good / logs.length
}

export function dueCards(cards: Flashcard[], now = Date.now()) {
  return cards
    .filter(c => new Date(c.dueAt).getTime() <= now)
    .sort((a, b) => new Date(a.dueAt).getTime() - new Date(b.dueAt).getTime())
}
