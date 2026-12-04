import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileText,
  GitBranch,
  History,
  Info,
  LoaderCircle,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react'
import { api, ApiError } from '../api'
import type { Analysis, AnalyzeResponse, ReviewRequest } from '../types'
import {
  downloadText,
  formatEvidence,
  formatNumber,
  formatTimestamp,
  pluralise,
  reviewStatusLabel,
  reviewTone,
  weightLabel,
} from '../utils'
import { Pill } from './Pill'

export function AnalysisView({
  response,
  onReviewed,
}: {
  response: AnalyzeResponse
  onReviewed?: (next: AnalyzeResponse) => void
}) {
  const [analysis, setAnalysis] = useState<Analysis>(response.analysis)
  const [markdown, setMarkdown] = useState(response.markdown)
  const [reviewer, setReviewer] = useState(() => {
    try {
      return localStorage.getItem('rubric-lens-reviewer') || ''
    } catch {
      return ''
    }
  })
  const [decision, setDecision] = useState<ReviewRequest['decision']>('approved')
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    setAnalysis(response.analysis)
    setMarkdown(response.markdown)
  }, [response])

  useEffect(() => {
    try {
      if (reviewer) localStorage.setItem('rubric-lens-reviewer', reviewer)
    } catch {
      // Storage can be unavailable; reviewing still works.
    }
  }, [reviewer])

  const reviewPending =
    analysis.review.status === 'pending_human_review' &&
    analysis.review.decision === null
  const approvalBlocked = analysis.mismatches.approval_blocked
  const warnings = analysis.mismatches.warning_count
  const critical = analysis.mismatches.critical_count

  async function submitReview() {
    if (!reviewer.trim()) {
      setError('Add the name of the qualified reviewer.')
      return
    }
    if (decision === 'approved' && approvalBlocked) {
      setError(
        'Critical rubric mismatches block approval. Request changes or reject the analysis instead.',
      )
      return
    }
    if (decision === 'approved' && warnings > 0 && !note.trim()) {
      setError(
        'This analysis has warning flags. Add a note acknowledging them before approval.',
      )
      return
    }
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      const next = await api.review(analysis.analysis_id, {
        reviewer: reviewer.trim(),
        decision,
        note: note.trim(),
      })
      setAnalysis(next.analysis)
      setMarkdown(next.markdown)
      onReviewed?.(next)
      setNote('')
      setNotice(
        next.analysis.review.status === 'approved'
          ? 'Analysis approved for explanatory use. No grade was assigned.'
          : 'Review decision recorded. The drafts remain unapproved.',
      )
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'The review decision could not be saved.',
      )
    } finally {
      setSaving(false)
    }
  }

  function downloadMarkdown() {
    downloadText(
      `${analysis.analysis_id}.md`,
      markdown,
      'text/markdown;charset=utf-8',
    )
    setNotice('Markdown downloaded.')
  }

  return (
    <div className="analysis-view">
      <div className="analysis-toolbar">
        <div className="analysis-ident">
          <Pill tone={reviewTone(analysis.review.status)}>
            {reviewStatusLabel(analysis.review.status)}
          </Pill>
          {critical > 0 ? (
            <Pill tone="danger">
              <ShieldAlert size={12} aria-hidden="true" />
              {pluralise(critical, 'critical flag')}
            </Pill>
          ) : null}
          {warnings > 0 ? (
            <Pill tone="warning">
              {pluralise(warnings, 'warning')}
            </Pill>
          ) : null}
          {critical === 0 && warnings === 0 ? (
            <Pill tone="success">
              <ShieldCheck size={12} aria-hidden="true" /> No mismatches
            </Pill>
          ) : null}
          <span className="analysis-id mono">{analysis.analysis_id}</span>
        </div>
        <button
          type="button"
          className="button button-secondary button-small"
          onClick={downloadMarkdown}
        >
          <Download size={15} /> Markdown
        </button>
      </div>

      <section className="stat-strip" aria-label="Analysis summary">
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <BookOpenCheck size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Criteria</span>
            <strong>{analysis.summary.criteria_count}</strong>
            <em>{pluralise(analysis.summary.example_count, 'example')} supplied</em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <Scale size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Total points</span>
            <strong>{formatNumber(analysis.summary.criteria_total_points)}</strong>
            <em>
              Declared {formatNumber(analysis.summary.declared_total_points)}
            </em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <AlertTriangle size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Mismatch flags</span>
            <strong>{analysis.mismatches.total_count}</strong>
            <em>
              {analysis.mismatches.critical_count} critical ·{' '}
              {analysis.mismatches.warning_count} warning
            </em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <ClipboardCheck size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Checklist</span>
            <strong>{analysis.checklist.counts.total}</strong>
            <em>{analysis.checklist.counts.verify} to verify</em>
          </span>
        </div>
      </section>

      <div className="analysis-layout">
        <div className="analysis-main">
          <section className="panel" aria-labelledby="overview-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Interpretation</span>
                <h2 id="overview-title">{analysis.rubric.exam.title}</h2>
                <p className="muted">
                  {analysis.rubric.exam.subject} ·{' '}
                  {analysis.rubric.exam.grade_level} · source{' '}
                  {analysis.rubric.source.name}
                </p>
              </div>
              <Pill tone={analysis.mismatches.approval_blocked ? 'danger' : 'success'}>
                {analysis.mismatches.approval_blocked
                  ? 'Approval blocked'
                  : 'Approval gate open'}
              </Pill>
            </div>
            <p className="analysis-summary-text">
              {analysis.mismatches.summary} The assistant extracted{' '}
              {pluralise(analysis.summary.criteria_count, 'criterion', 'criteria')}{' '}
              and produced {pluralise(analysis.explanations.draft_count, 'draft')}.
              No final grade is assigned.
            </p>
            <div className="analysis-facts">
              <div>
                <span>Points difference</span>
                <strong>
                  {formatNumber(analysis.summary.points_difference, 'None')}
                </strong>
              </div>
              <div>
                <span>Computed weight</span>
                <strong>{formatNumber(analysis.summary.computed_weight_total)}%</strong>
              </div>
              <div>
                <span>Declared weight</span>
                <strong>
                  {formatNumber(analysis.summary.declared_weight_total, 'None')}%
                </strong>
              </div>
              <div>
                <span>Generated</span>
                <strong>{formatTimestamp(analysis.generated_at_utc)}</strong>
              </div>
            </div>
            <p className="fine-print">
              {analysis.grading.policy} Final grade: none. Grades assigned:{' '}
              {analysis.grading.grades_assigned ? 'yes' : 'no'}.
            </p>
          </section>

          <section className="panel" aria-labelledby="flags-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Source integrity</span>
                <h2 id="flags-title">Mismatch flags</h2>
              </div>
              <Pill
                tone={
                  analysis.mismatches.total_count === 0 ? 'success' : 'warning'
                }
              >
                {analysis.mismatches.total_count === 0
                  ? 'Nothing flagged'
                  : pluralise(analysis.mismatches.total_count, 'flag')}
              </Pill>
            </div>
            {analysis.mismatches.flags.length === 0 ? (
              <div className="clean-source">
                <CheckCircle2 size={20} aria-hidden="true" />
                <div>
                  <strong>No rubric inconsistencies detected</strong>
                  <p>
                    Points, weights, examples and descriptors agree under the
                    configured tolerance of{' '}
                    {analysis.mismatches.weight_tolerance_percent}%.
                  </p>
                </div>
              </div>
            ) : (
              <ul className="flag-list">
                {analysis.mismatches.flags.map((flag, index) => (
                  <li
                    key={`${flag.code}-${flag.criterion_id ?? 'exam'}-${index}`}
                    className={`flag-card flag-${flag.severity}`}
                  >
                    <div className="flag-head">
                      <Pill tone={flag.severity === 'critical' ? 'danger' : 'warning'}>
                        {flag.severity}
                      </Pill>
                      <span className="mono">{flag.code}</span>
                      {flag.criterion_id ? (
                        <span className="mono">{flag.criterion_id}</span>
                      ) : (
                        <span>Exam scope</span>
                      )}
                    </div>
                    <p>{flag.message}</p>
                    <dl className="flag-evidence">
                      {Object.entries(flag.evidence).map(([key, value]) => (
                        <div key={key}>
                          <dt>{key.replaceAll('_', ' ')}</dt>
                          <dd>{formatEvidence(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="panel" aria-labelledby="criteria-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Rubric map</span>
                <h2 id="criteria-title">Criteria and scoring levels</h2>
              </div>
              <span className="muted small">
                {pluralise(analysis.rubric.criteria.length, 'criterion', 'criteria')}
              </span>
            </div>
            <div className="criterion-list">
              {analysis.rubric.criteria.map((criterion) => (
                <details key={criterion.criterion_id} className="criterion-card">
                  <summary>
                    <span className="criterion-index">{criterion.index}</span>
                    <span className="criterion-summary">
                      <strong>{criterion.title}</strong>
                      <em>
                        {formatNumber(criterion.max_points)} points ·{' '}
                        {weightLabel(criterion)}
                      </em>
                    </span>
                    <Pill tone={criterion.levels.length > 0 ? 'success' : 'warning'}>
                      {pluralise(criterion.levels.length, 'level')}
                    </Pill>
                  </summary>
                  <div className="criterion-body">
                    <p>{criterion.description}</p>
                    {criterion.levels.length > 0 ? (
                      <div className="level-list">
                        {criterion.levels.map((level) => (
                          <div key={`${criterion.criterion_id}-${level.label}`} className="level-row">
                            <div>
                              <strong>{level.label}</strong>
                              <span>{formatNumber(level.points)} pts</span>
                            </div>
                            <p>{level.descriptor}</p>
                          </div>
                        ))}
                      </div>
                    ) : null}
                    {criterion.examples.length > 0 ? (
                      <div className="criterion-extra">
                        <strong>Rubric-supplied examples</strong>
                        <ul>
                          {criterion.examples.map((example) => (
                            <li key={example}>{example}</li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                    {criterion.common_errors.length > 0 ? (
                      <div className="criterion-extra">
                        <strong>Common errors named in the rubric</strong>
                        <ul>
                          {criterion.common_errors.map((item) => (
                            <li key={item}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </div>
                </details>
              ))}
            </div>
          </section>

          <section className="panel" aria-labelledby="drafts-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Explanatory drafts</span>
                <h2 id="drafts-title">Rubric language, not a grade</h2>
              </div>
              <Pill tone="warning">Drafts only</Pill>
            </div>
            <p className="muted">
              These drafts restate the rubric's own requirements and descriptors.
              They do not score student work and remain unusable until a named
              reviewer approves them.
            </p>
            <div className="draft-list">
              {analysis.explanations.drafts.map((draft) => (
                <details key={draft.draft_id} className="draft-card">
                  <summary>
                    <span className="draft-number">{draft.draft_id}</span>
                    <span className="draft-summary">
                      <strong>{draft.criterion_title}</strong>
                      <em>
                        {formatNumber(draft.points)} points ·{' '}
                        {draft.weight_note}
                      </em>
                    </span>
                    <Pill tone={draft.approved_for_use ? 'success' : 'warning'}>
                      {draft.approved_for_use ? 'Approved' : 'Draft'}
                    </Pill>
                  </summary>
                  <div className="draft-body">
                    <p className="draft-teaching">{draft.teaching_summary}</p>
                    {draft.full_credit_level.descriptor ? (
                      <div className="full-credit">
                        <strong>
                          Full credit · {draft.full_credit_level.label ?? 'Descriptor'}
                        </strong>
                        <p>{draft.full_credit_level.descriptor}</p>
                      </div>
                    ) : null}
                    {draft.example_status === 'missing' ? (
                      <p className="draft-missing">
                        <AlertTriangle size={14} aria-hidden="true" /> The rubric
                        supplied no example for this criterion.
                      </p>
                    ) : null}
                    <pre className="draft-markdown">
                      {draft.student_explanation_markdown}
                    </pre>
                  </div>
                </details>
              ))}
            </div>
          </section>

          <section className="panel" aria-labelledby="checklist-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Reviewer checklist</span>
                <h2 id="checklist-title">What a person must verify</h2>
              </div>
              <Pill tone="info">
                {analysis.checklist.counts.checked} of{' '}
                {analysis.checklist.counts.total} checked
              </Pill>
            </div>
            <p className="muted">{analysis.checklist.instructions}</p>
            <ul className="checklist-list">
              {analysis.checklist.items.map((item) => (
                <li key={item.item_id}>
                  <span className="checklist-mark" aria-hidden="true">
                    {item.status === 'action_required' ? (
                      <AlertTriangle size={14} />
                    ) : (
                      <span />
                    )}
                  </span>
                  <div>
                    <strong>{item.action}</strong>
                    <p>{item.evidence}</p>
                    {item.flag_codes.length > 0 ? (
                      <div className="signal-list">
                        {item.flag_codes.map((code) => (
                          <Pill key={code} tone="warning">
                            {code}
                          </Pill>
                        ))}
                      </div>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel" aria-labelledby="history-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Audit trail</span>
                <h2 id="history-title">Analysis history</h2>
              </div>
              <History size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <ol className="history-list">
              {analysis.history.map((entry, index) => (
                <li key={`${entry.timestamp_utc}-${index}`}>
                  <strong>{entry.action.replaceAll('_', ' ')}</strong>
                  <span>
                    {formatTimestamp(entry.timestamp_utc)} · {entry.actor}
                  </span>
                  {entry.decision ? <em>{entry.decision.replaceAll('_', ' ')}</em> : null}
                  {entry.note ? <p>{entry.note}</p> : null}
                </li>
              ))}
            </ol>
          </section>
        </div>

        <aside className="analysis-aside" aria-label="Review and limitations">
          <section className="panel review-panel" aria-labelledby="review-title">
            <span className="eyebrow">Human gate</span>
            <h2 id="review-title">Review the drafts</h2>
            {reviewPending ? (
              <>
                <p className="muted small">
                  Approval applies to explanatory drafts only. It never assigns a
                  final grade.
                </p>
                {approvalBlocked ? (
                  <div className="inline-alert inline-alert-small">
                    <AlertTriangle size={16} aria-hidden="true" />
                    <p>
                      Critical mismatches block approval. Request changes or reject.
                    </p>
                  </div>
                ) : null}
                <div className="field">
                  <label htmlFor="reviewer-name">Reviewer</label>
                  <input
                    id="reviewer-name"
                    value={reviewer}
                    onChange={(event) => setReviewer(event.target.value)}
                    placeholder="Qualified reviewer"
                    maxLength={80}
                  />
                </div>
                <div className="field">
                  <label htmlFor="review-decision">Decision</label>
                  <select
                    id="review-decision"
                    value={decision}
                    onChange={(event) =>
                      setDecision(event.target.value as ReviewRequest['decision'])
                    }
                  >
                    <option value="approved">Approve drafts</option>
                    <option value="changes_requested">Request changes</option>
                    <option value="rejected">Reject</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="review-note">Note</label>
                  <textarea
                    id="review-note"
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    rows={3}
                    placeholder={
                      warnings > 0
                        ? 'Required when acknowledging warning flags'
                        : 'Optional review note'
                    }
                  />
                  {warnings > 0 ? (
                    <p className="field-help">
                      {pluralise(warnings, 'warning flag')} must be acknowledged in
                      the note before approval.
                    </p>
                  ) : null}
                </div>
                {error ? (
                  <div className="inline-alert inline-alert-small" role="alert">
                    <AlertTriangle size={16} aria-hidden="true" />
                    <p>{error}</p>
                  </div>
                ) : null}
                {notice ? (
                  <div className="inline-note" role="status">
                    <CheckCircle2 size={15} aria-hidden="true" />
                    <span>{notice}</span>
                  </div>
                ) : null}
                <button
                  type="button"
                  className="button button-primary"
                  onClick={() => void submitReview()}
                  disabled={saving || (decision === 'approved' && approvalBlocked)}
                >
                  {saving ? (
                    <LoaderCircle size={15} className="spin" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 size={15} />
                  )}
                  {saving ? 'Recording decision' : 'Record decision'}
                </button>
              </>
            ) : (
              <div className="review-complete">
                <CheckCircle2 size={20} aria-hidden="true" />
                <div>
                  <strong>{reviewStatusLabel(analysis.review.status)}</strong>
                  <p>
                    {analysis.review.reviewer ?? 'A reviewer'} ·{' '}
                    {formatTimestamp(analysis.review.reviewed_at_utc)}
                  </p>
                  {analysis.review.note ? <p>{analysis.review.note}</p> : null}
                </div>
              </div>
            )}
          </section>

          <section className="panel compact-panel">
            <span className="eyebrow">What this is</span>
            <h2>Explanatory, not evaluative</h2>
            <ul className="check-list">
              <li>
                <CheckCircle2 size={14} aria-hidden="true" />
                Extracts criteria, points, weights and descriptors from the source.
              </li>
              <li>
                <CheckCircle2 size={14} aria-hidden="true" />
                Drafts explanations using only rubric language.
              </li>
              <li>
                <XCircle size={14} aria-hidden="true" />
                Never scores student answers or assigns a final grade.
              </li>
              <li>
                <XCircle size={14} aria-hidden="true" />
                Never approves its own drafts.
              </li>
            </ul>
          </section>

          <section className="panel compact-panel">
            <span className="eyebrow">Limitations</span>
            <h2>Read the fine print</h2>
            <ul className="limitations-list">
              {analysis.limitations.map((limitation) => (
                <li key={limitation}>
                  <Info size={13} aria-hidden="true" /> {limitation}
                </li>
              ))}
            </ul>
          </section>

          <section className="panel compact-panel">
            <span className="eyebrow">Trace</span>
            <h2>Source and record</h2>
            <dl className="summary-list summary-list-stack">
              <div>
                <dt>Analysis</dt>
                <dd className="mono">{analysis.analysis_id}</dd>
              </div>
              <div>
                <dt>Method</dt>
                <dd>{analysis.assistant.method}</dd>
              </div>
              <div>
                <dt>Fingerprint</dt>
                <dd className="mono">{analysis.rubric_fingerprint.slice(0, 16)}…</dd>
              </div>
              <div>
                <dt>Review scope</dt>
                <dd>{analysis.review.approval_scope}</dd>
              </div>
            </dl>
            <button
              type="button"
              className="button button-secondary"
              onClick={downloadMarkdown}
            >
              <FileText size={15} /> Download Markdown
            </button>
          </section>
        </aside>
      </div>

      {notice && !reviewPending ? (
        <p className="analysis-toast-note" role="status">
          <Sparkles size={14} aria-hidden="true" /> {notice}
        </p>
      ) : null}
      <p className="fine-print analysis-footnote">
        <GitBranch size={13} aria-hidden="true" /> Analysis status:{' '}
        {analysis.status.replaceAll('_', ' ')}. Review status:{' '}
        {analysis.review.status.replaceAll('_', ' ')}. This tool provides
        explanatory drafts only and does not assign grades.
      </p>
    </div>
  )
}
