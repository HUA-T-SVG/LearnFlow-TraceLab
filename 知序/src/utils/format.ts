const DAY = 86400000

export function clamp(n: number, min: number, max: number) {
  return Math.min(max, Math.max(min, n))
}

export function pct(n: number, digits = 0) {
  return `${(n * 100).toFixed(digits)}%`
}

export function dayDiff(target: string, base = new Date()) {
  const t = new Date(`${target}T00:00:00`).getTime()
  const b = new Date(base.getFullYear(), base.getMonth(), base.getDate()).getTime()
  return Math.round((t - b) / DAY)
}

export function countdownText(date: string) {
  const d = dayDiff(date)
  if (d > 0) return `距目标还有 ${d} 天`
  if (d === 0) return '今天是目标日'
  return `已超过目标日 ${Math.abs(d)} 天`
}

export function relativeTime(iso?: string) {
  if (!iso) return '—'
  const diff = Date.now() - new Date(iso).getTime()
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < DAY) return `${Math.floor(diff / 3600000)} 小时前`
  if (diff < DAY * 7) return `${Math.floor(diff / DAY)} 天前`
  return new Date(iso).toLocaleDateString('zh-CN')
}

export function dateLabel(iso: string) {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`)
  return `${d.getMonth() + 1}月${d.getDate()}日`
}

export function weekdayLabel(iso: string) {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`)
  return ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][d.getDay()]
}

export function todayISO() {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function dateOffset(n: number) {
  const d = new Date(Date.now() + n * DAY)
  const p = (v: number) => String(v).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function intervalLabel(days: number) {
  if (days < 1) return '<1 天'
  if (days < 30) return `${Math.round(days)} 天`
  if (days < 365) return `${(days / 30).toFixed(1)} 个月`
  return `${(days / 365).toFixed(1)} 年`
}

export function escapeHtml(s: string) {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

export function renderMarkdown(src: string): string {
  const lines = escapeHtml(src || '').split('\n')
  const out: string[] = []
  let inList = false
  let inQuote = false

  const inline = (s: string) =>
    s
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\[(\d+)\]/g, '<span class="cite-ref" data-idx="$1">[$1]</span>')

  const closeList = () => {
    if (inList) { out.push('</ul>'); inList = false }
  }
  const closeQuote = () => {
    if (inQuote) { out.push('</blockquote>'); inQuote = false }
  }

  for (const raw of lines) {
    const line = raw.trimEnd()
    if (!line.trim()) {
      closeList(); closeQuote()
      continue
    }
    if (/^###\s+/.test(line)) {
      closeList(); closeQuote()
      out.push(`<h4>${inline(line.replace(/^###\s+/, ''))}</h4>`)
    } else if (/^##\s+/.test(line)) {
      closeList(); closeQuote()
      out.push(`<h3>${inline(line.replace(/^##\s+/, ''))}</h3>`)
    } else if (/^>\s?/.test(line)) {
      closeList()
      if (!inQuote) { out.push('<blockquote>'); inQuote = true }
      out.push(`<p>${inline(line.replace(/^>\s?/, ''))}</p>`)
    } else if (/^[-*]\s+/.test(line)) {
      closeQuote()
      if (!inList) { out.push('<ul>'); inList = true }
      out.push(`<li>${inline(line.replace(/^[-*]\s+/, ''))}</li>`)
    } else {
      closeList(); closeQuote()
      out.push(`<p>${inline(line)}</p>`)
    }
  }
  closeList(); closeQuote()
  return out.join('')
}

export function downloadText(filename: string, content: string) {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
