import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  FolderOpen,
  Scale,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { AnalysisView } from '../components/AnalysisView'
import { RubricComposer } from '../components/RubricComposer'
import { ErrorState, LoadingState } from '../components/States'
import { useToast } from '../components/ToastProvider'
import { useMeta } from '../hooks/useApiResources'
import type { AnalyzeResponse } from '../types'
import { formatNumber } from '../utils'

export default function WorkspacePage() {
  const meta = useMeta()
  const { pushToast } = useToast()
  const [result, setResult] = useState<AnalyzeResponse | null>(null)
  const resultRef = useRef<HTMLDivElement>(null)

  function handleAnalyzed(response: AnalyzeResponse) {
    setResult(response)
    pushToast(
      'success',
      'Analysis ready',
      `${response.analysis.analysis_id} saved for human review.`,
    )
    window.requestAnimationFrame(() =>
      resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="Rubric interpretation"
        title="Read the rubric. Keep the evidence. Never assign the grade."
        description="Rubric Lens extracts criteria, weights, descriptors and examples from an exam rubric, drafts explanatory language, flags inconsistencies and hands the decision to a qualified reviewer."
        action={
          <Link to="/analyses" className="button button-secondary">
            <FolderOpen size={16} /> Saved analyses
          </Link>
        }
      />

      {meta.data ? (
        <div className="stat-strip" aria-label="Rubric Lens overview">
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <FileSearch size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Saved analyses</span>
              <strong>{formatNumber(meta.data.counts.saved_analyses)}</strong>
              <em>Stored on this service</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <ClipboardCheck size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Pending review</span>
              <strong>{formatNumber(meta.data.counts.pending_reviews)}</strong>
              <em>Human decision required</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <CheckCircle2 size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Approved drafts</span>
              <strong>{formatNumber(meta.data.counts.approved_analyses)}</strong>
              <em>Explanatory use only</em>
            </span>
          </div>
          <div className="stat">
            <span className="stat-icon" aria-hidden="true">
              <Scale size={18} />
            </span>
            <span className="stat-copy">
              <span className="stat-label">Weight tolerance</span>
              <strong>{formatNumber(meta.data.validation.weight_tolerance_percent)}%</strong>
              <em>Mismatch threshold</em>
            </span>
          </div>
        </div>
      ) : null}

      {result ? (
        <div ref={resultRef} className="result-region">
          <div className="result-actions-bar">
            <div>
              <span className="eyebrow">Latest analysis</span>
              <strong>{result.analysis.rubric.exam.title}</strong>
            </div>
            <button
              type="button"
              className="button button-secondary"
              onClick={() => setResult(null)}
            >
              <ScanSearch size={15} /> Analyze another rubric
            </button>
          </div>
          <AnalysisView
            response={result}
            onReviewed={(next) => setResult(next)}
          />
        </div>
      ) : (
        <div className="workspace-grid">
          <div className="workspace-main">
            {meta.loading ? (
              <section className="panel">
                <LoadingState label="Loading Rubric Lens" rows={5} />
              </section>
            ) : meta.error || !meta.data ? (
              <ErrorState
                title="The rubric desk could not load"
                message={meta.error ?? 'The service returned no configuration.'}
                onRetry={meta.reload}
              />
            ) : (
              <RubricComposer meta={meta.data} onAnalyzed={handleAnalyzed} />
            )}
          </div>

          <aside className="workspace-aside" aria-label="What Rubric Lens produces">
            <section className="panel compact-panel">
              <span className="eyebrow">The output</span>
              <h2>Evidence first, prose second</h2>
              <ol className="step-list">
                <li>
                  <span className="step-number">1</span>
                  <div>
                    <strong>Rubric map</strong>
                    <p>
                      Criteria, points, declared and computed weights, levels,
                      examples and common errors.
                    </p>
                  </div>
                </li>
                <li>
                  <span className="step-number">2</span>
                  <div>
                    <strong>Mismatch flags</strong>
                    <p>
                      Point totals, weight disagreements, missing examples and
                      inconsistent descriptors are checked against the source.
                    </p>
                  </div>
                </li>
                <li>
                  <span className="step-number">3</span>
                  <div>
                    <strong>Explanatory drafts</strong>
                    <p>
                      Each criterion gets a draft that restates the rubric. Every
                      one is labelled unapproved until a person signs off.
                    </p>
                  </div>
                </li>
                <li>
                  <span className="step-number">4</span>
                  <div>
                    <strong>Reviewer checklist</strong>
                    <p>
                      The reviewer sees exactly what to verify and can approve,
                      request changes or reject the analysis.
                    </p>
                  </div>
                </li>
              </ol>
              <Link to="/how-it-works" className="text-link">
                Read the safeguards <ArrowRight size={14} />
              </Link>
            </section>

            <section className="panel guardrail-panel">
              <div className="guardrail-icon" aria-hidden="true">
                <ShieldCheck size={22} />
              </div>
              <h2>No score. No final grade.</h2>
              <ul className="check-list">
                <li>
                  <Scale size={15} aria-hidden="true" />
                  Points are read from the rubric, never awarded to a student.
                </li>
                <li>
                  <ShieldAlert size={15} aria-hidden="true" />
                  Critical mismatches block approval.
                </li>
                <li>
                  <ClipboardCheck size={15} aria-hidden="true" />
                  A named reviewer must approve every draft before use.
                </li>
                <li>
                  <XCircle size={15} aria-hidden="true" />
                  The assistant cannot approve its own output.
                </li>
              </ul>
              <p className="fine-print">
                The rule-based extractor supports JSON, Markdown and plain-text
                rubrics. It does not call an external model.
              </p>
            </section>
          </aside>
        </div>
      )}
    </>
  )
}
