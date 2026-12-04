import type { Criterion, Review } from './types'

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return 'Unknown date'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function pluralise(
  count: number,
  singular: string,
  plural?: string,
): string {
  return `${count} ${count === 1 ? singular : (plural ?? `${singular}s`)}`
}

export function formatNumber(
  value: number | null | undefined,
  fallback = '—',
): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return fallback
  }
  return new Intl.NumberFormat('en-GB', {
    maximumFractionDigits: 2,
  }).format(value)
}

export function reviewStatusLabel(value: Review['status']): string {
  switch (value) {
    case 'approved':
      return 'Approved for explanatory use'
    case 'changes_requested':
      return 'Changes requested'
    case 'rejected':
      return 'Rejected'
    default:
      return 'Pending human review'
  }
}

export function reviewTone(
  value: Review['status'],
): 'neutral' | 'success' | 'warning' | 'danger' {
  switch (value) {
    case 'approved':
      return 'success'
    case 'changes_requested':
      return 'warning'
    case 'rejected':
      return 'danger'
    default:
      return 'neutral'
  }
}

export function weightLabel(criterion: Criterion): string {
  if (
    criterion.declared_weight_present &&
    criterion.declared_weight_percent !== null
  ) {
    return `${formatNumber(criterion.declared_weight_percent)}% declared`
  }
  if (criterion.computed_weight_percent !== null) {
    return `${formatNumber(criterion.computed_weight_percent)}% computed`
  }
  return 'Weight not available'
}

export function formatEvidence(value: unknown): string {
  if (value === null || value === undefined) return 'Not recorded'
  if (Array.isArray(value)) {
    return value.length ? value.map((item) => formatEvidence(item)).join('; ') : 'None'
  }
  if (typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .map(([key, item]) => `${key.replaceAll('_', ' ')}: ${formatEvidence(item)}`)
      .join('; ')
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

export function truncate(value: string, max = 180): string {
  const text = value.trim()
  if (text.length <= max) return text
  return `${text.slice(0, max - 1).trimEnd()}…`
}

export function safeFilename(value: string): string {
  return (
    value
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 60) || 'rubric-analysis'
  )
}

export function downloadText(
  filename: string,
  content: string,
  type = 'text/markdown;charset=utf-8',
): void {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // Fall back to the selection-based path below.
    }
  }

  let field: HTMLTextAreaElement | null = null
  try {
    field = document.createElement('textarea')
    field.value = text
    field.setAttribute('readonly', '')
    field.style.position = 'fixed'
    field.style.top = '0'
    field.style.left = '-9999px'
    field.style.opacity = '0'
    document.body.appendChild(field)
    field.focus()
    field.select()
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    field?.remove()
  }
}
