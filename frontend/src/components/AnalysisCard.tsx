import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  BookOpenCheck,
  CalendarDays,
  FileText,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import type { AnalysisSummary } from '../types'
import {
  formatDate,
  pluralise,
  reviewStatusLabel,
  reviewTone,
} from '../utils'
import { Pill } from './Pill'

export function AnalysisCard({ analysis }: { analysis: AnalysisSummary }) {
  return (
    <Link
      to={`/analyses/${encodeURIComponent(analysis.analysis_id)}`}
      className="deck-card analysis-card"
    >
      <div className="deck-card-head">
        <Pill tone={reviewTone(analysis.review_status)}>
          {reviewStatusLabel(analysis.review_status)}
        </Pill>
        {analysis.approval_blocked ? (
          <Pill tone="danger">
            <ShieldAlert size={12} aria-hidden="true" /> Blocked
          </Pill>
        ) : (
          <Pill tone="success">
            <ShieldCheck size={12} aria-hidden="true" /> Gate open
          </Pill>
        )}
      </div>
      <h2>{analysis.exam_title}</h2>
      <p className="deck-source">
        <FileText size={14} aria-hidden="true" /> {analysis.source_name} ·{' '}
        {analysis.subject} · {analysis.grade_level}
      </p>
      <div className="deck-meta">
        <span>
          <BookOpenCheck size={13} aria-hidden="true" />
          {pluralise(analysis.criteria_count, 'criterion', 'criteria')} ·{' '}
          {pluralise(analysis.draft_count, 'draft')}
        </span>
        <span>
          <CalendarDays size={13} aria-hidden="true" />
          {formatDate(analysis.generated_at_utc)}
        </span>
      </div>
      <div className="analysis-card-flags">
        {analysis.critical_flag_count > 0 ? (
          <span className="flag-count critical">
            {pluralise(analysis.critical_flag_count, 'critical')}
          </span>
        ) : null}
        {analysis.warning_flag_count > 0 ? (
          <span className="flag-count warning">
            {pluralise(analysis.warning_flag_count, 'warning')}
          </span>
        ) : null}
        {analysis.critical_flag_count === 0 &&
        analysis.warning_flag_count === 0 ? (
          <span className="flag-count clean">No mismatch flags</span>
        ) : null}
        <span>
          Checklist {analysis.checklist_checked}/{analysis.checklist_total}
        </span>
      </div>
      <div className="deck-card-foot">
        <span className="mono">{analysis.analysis_id}</span>
        <span className="open-deck">
          Open analysis <ArrowUpRight size={14} aria-hidden="true" />
        </span>
      </div>
    </Link>
  )
}
