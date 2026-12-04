import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  FolderOpen,
  Search,
  ShieldAlert,
  ScanSearch,
} from 'lucide-react'
import { AnalysisCard } from '../components/AnalysisCard'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useAnalyses } from '../hooks/useApiResources'
import type { AnalysisSummary } from '../types'
import { pluralise } from '../utils'

type ReviewFilter = 'all' | 'pending' | 'approved' | 'other'

const filters: Array<[ReviewFilter, string]> = [
  ['all', 'All analyses'],
  ['pending', 'Pending review'],
  ['approved', 'Approved'],
  ['other', 'Changes / rejected'],
]

function matchesFilter(item: AnalysisSummary, filter: ReviewFilter) {
  if (filter === 'all') return true
  if (filter === 'pending') return item.review_status === 'pending_human_review'
  if (filter === 'approved') return item.review_status === 'approved'
  return (
    item.review_status === 'changes_requested' ||
    item.review_status === 'rejected'
  )
}

export default function AnalysesPage() {
  const analyses = useAnalyses()
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<ReviewFilter>('all')

  const visible = useMemo(() => {
    const items = analyses.data?.analyses ?? []
    const needle = query.trim().toLowerCase()
    return items.filter((item) => {
      if (!matchesFilter(item, filter)) return false
      if (!needle) return true
      return [
        item.analysis_id,
        item.exam_title,
        item.exam_id,
        item.subject,
        item.grade_level,
        item.source_name,
      ]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })
  }, [analyses.data, filter, query])

  const counts = useMemo(() => {
    const items = analyses.data?.analyses ?? []
    return {
      all: items.length,
      pending: items.filter((item) => item.review_status === 'pending_human_review')
        .length,
      approved: items.filter((item) => item.review_status === 'approved').length,
      other: items.filter(
        (item) =>
          item.review_status === 'changes_requested' ||
          item.review_status === 'rejected',
      ).length,
      blocked: items.filter((item) => item.approval_blocked).length,
    }
  }, [analyses.data])

  return (
    <>
      <PageHeader
        eyebrow="Saved analyses"
        title="Every interpretation keeps its source and review trail."
        description="Open a saved analysis to inspect criterion evidence, mismatch flags, explanatory drafts and the reviewer's decision. Drafts are never grades."
        action={
          <Link to="/" className="button button-primary">
            <ScanSearch size={16} /> Analyze a rubric
          </Link>
        }
      />

      {analyses.data ? (
        <div className="stat-strip" aria-label="Analysis library facts">
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <FolderOpen size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Saved</span>
              <strong>{counts.all}</strong>
              <em>Interpretation records</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <ClipboardCheck size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Pending review</span>
              <strong>{counts.pending}</strong>
              <em>Awaiting a person</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <CheckCircle2 size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Approved</span>
              <strong>{counts.approved}</strong>
              <em>Explanatory use only</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <ShieldAlert size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Approval blocked</span>
              <strong>{counts.blocked}</strong>
              <em>Critical source mismatches</em>
            </span>
          </div>
        </div>
      ) : null}

      {analyses.data ? (
        <div className="library-toolbar">
          <div className="search-field">
            <Search size={16} aria-hidden="true" />
            <label htmlFor="analysis-search" className="visually-hidden">
              Search analyses
            </label>
            <input
              id="analysis-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search exam, subject, source or analysis ID"
            />
          </div>
          <div className="segmented" role="group" aria-label="Filter by review status">
            {filters.map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={`segment ${filter === value ? 'active' : ''}`}
                aria-pressed={filter === value}
                onClick={() => setFilter(value)}
              >
                {label}
                <span className="segment-count">{counts[value]}</span>
              </button>
            ))}
          </div>
          <span className="result-count">
            {visible.length} of {counts.all}
          </span>
        </div>
      ) : null}

      {analyses.loading ? (
        <section className="panel">
          <LoadingState label="Loading saved analyses" rows={4} />
        </section>
      ) : analyses.error ? (
        <ErrorState
          title="Saved analyses could not be loaded"
          message={analyses.error}
          onRetry={analyses.reload}
        />
      ) : analyses.data && analyses.data.count === 0 ? (
        <EmptyState
          icon={<FileSearch size={22} />}
          title="No analyses yet"
          message="Load a sample rubric or paste your own. The interpreter will extract criteria and prepare a review record."
          action={
            <Link to="/" className="button button-primary">
              Analyze a rubric
            </Link>
          }
        />
      ) : visible.length === 0 ? (
        <EmptyState
          icon={<Search size={22} />}
          title="No analyses match those filters"
          message="Try a different search or switch back to all analyses."
          action={
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setQuery('')
                setFilter('all')
              }}
            >
              Clear filters
            </button>
          }
        />
      ) : (
        <div className="deck-grid">
          {visible.map((item) => (
            <AnalysisCard key={item.analysis_id} analysis={item} />
          ))}
        </div>
      )}

      {visible.length > 0 ? (
        <p className="log-footnote">
          {pluralise(visible.length, 'analysis', 'analyses')} shown. Review labels
          describe draft status, not a student result.
        </p>
      ) : null}
    </>
  )
}
