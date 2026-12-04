import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  FileText,
  GitBranch,
  Lock,
  Scale,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { useMeta } from '../hooks/useApiResources'

export default function HowItWorksPage() {
  const meta = useMeta()

  return (
    <>
      <PageHeader
        eyebrow="How it works"
        title="Rubric evidence, not an automated examiner."
        description="Rubric Lens reads the assessment document, extracts its rules and checks them for internal consistency. It writes explanatory drafts from the rubric's own words. It never scores a student or assigns a grade."
        action={
          <Link to="/" className="button button-primary">
            <ScanSearch size={16} /> Analyze a rubric
          </Link>
        }
      />

      <div className="how-grid">
        <div className="how-main">
          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <FileText size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 1 · Input</span>
                <h2>Three supported rubric formats</h2>
              </div>
            </div>
            <div className="rule-grid">
              <div className="rule-card">
                <Pill tone="info">JSON</Pill>
                <p>
                  A structured document with exam metadata, criteria, points,
                  weights, levels, examples and common errors. This is the
                  richest input.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="info">Markdown</Pill>
                <p>
                  Headings define criteria and rubric sections. Point values and
                  weights are read from the text where they are explicit.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="info">Plain text</Pill>
                <p>
                  The same rule-based extractor looks for criterion blocks,
                  points, levels and examples without relying on layout.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="neutral">Limits</Pill>
                <p>
                  Up to{' '}
                  {meta.data
                    ? `${Math.round(meta.data.input.max_file_bytes / 1024)} KB`
                    : 'the configured size'}{' '}
                  and the extensions .json, .md, .markdown or .txt.
                </p>
              </div>
            </div>
            <p>
              The source filename is stored with the analysis. The rubric
              fingerprint identifies the content used, so a later change to the
              source file cannot silently alter an existing review record.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <FileSearch size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 2 · Extraction</span>
                <h2>What the interpreter maps</h2>
              </div>
            </div>
            <ul className="how-checklist">
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Exam title, subject, grade level and declared total points.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Every criterion's description, maximum points and declared weight.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Scoring levels with their labels, points and descriptors.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Rubric-supplied examples and common errors, kept separate from
                generated summary text.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Computed weights, so declared and calculated shares can be compared.
              </li>
            </ul>
            <p>
              Extraction is deterministic. There is no language model reading the
              document, no confidence score and no invented criterion.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <ShieldAlert size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 3 · Integrity checks</span>
                <h2>Mismatches are surfaced, not smoothed over</h2>
              </div>
            </div>
            <div className="export-rules">
              <div>
                <Scale size={17} aria-hidden="true" />
                <div>
                  <strong>Point totals</strong>
                  <p>
                    The declared exam total is compared with the sum of criterion
                    points. A disagreement is flagged.
                  </p>
                </div>
              </div>
              <div>
                <Scale size={17} aria-hidden="true" />
                <div>
                  <strong>Weight consistency</strong>
                  <p>
                    Declared weights are compared with computed point shares and a
                    configured tolerance. Both totals should reach 100%.
                  </p>
                </div>
              </div>
              <div>
                <ShieldAlert size={17} aria-hidden="true" />
                <div>
                  <strong>Missing evidence</strong>
                  <p>
                    Criteria without examples, incomplete level sets and
                    inconsistent point values are flagged for a person to resolve.
                  </p>
                </div>
              </div>
              <div>
                <GitBranch size={17} aria-hidden="true" />
                <div>
                  <strong>Critical vs warning</strong>
                  <p>
                    Critical flags block approval. Warnings can be approved only
                    when the reviewer records a note acknowledging them.
                  </p>
                </div>
              </div>
            </div>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <Sparkles size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 4 · Drafts</span>
                <h2>Explanations built only from rubric language</h2>
              </div>
            </div>
            <p>
              For each criterion, the assistant assembles a draft explanation from
              the criterion description, full-credit descriptor, scoring levels,
              examples and common errors. The draft repeats the rubric's own rules;
              it does not add requirements, remove them or reword them into a new
              rule.
            </p>
            <div className="review-flow">
              <div>
                <Pill tone="warning">Draft</Pill>
                <p>Every explanation starts labelled as a draft and unapproved.</p>
              </div>
              <span className="flow-arrow" aria-hidden="true">
                <ArrowRight size={16} />
              </span>
              <div>
                <Pill tone="success">Approved for explanatory use</Pill>
                <p>
                  A named reviewer accepts the wording. It is still not a grade.
                </p>
              </div>
              <span className="flow-arrow" aria-hidden="true">
                <ArrowRight size={16} />
              </span>
              <div>
                <Pill tone="danger">Changes or rejected</Pill>
                <p>
                  The reviewer records why. The drafts stay unapproved.
                </p>
              </div>
            </div>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <ClipboardCheck size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 5 · Review</span>
                <h2>The checklist supports a person, it does not replace one</h2>
              </div>
            </div>
            <p>
              Before deciding, the reviewer sees a checklist of concrete actions:
              confirm point totals, compare weights, check every descriptor and
              example, read each draft against its criterion, and confirm that no
              draft contains a grade. The interface cannot tick these on the
              reviewer's behalf; the decision records the reviewer's name.
            </p>
            <div className="inline-note">
              <ShieldCheck size={16} aria-hidden="true" />
              <span>
                Critical mismatch flags block the approve action. A warning flag
                requires an acknowledgement note.
              </span>
            </div>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <Lock size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Guardrails</span>
                <h2>What Rubric Lens will not do</h2>
              </div>
            </div>
            <ul className="how-checklist">
              <li>
                <XCircle size={16} aria-hidden="true" />
                It does not score a student response.
              </li>
              <li>
                <XCircle size={16} aria-hidden="true" />
                It does not assign a final grade, points total or pass/fail result.
              </li>
              <li>
                <XCircle size={16} aria-hidden="true" />
                It does not approve its own drafts or bypass critical flags.
              </li>
              <li>
                <XCircle size={16} aria-hidden="true" />
                It does not call an external model or fabricate a rubric criterion.
              </li>
            </ul>
            <div className="tech-panel">
              <div>
                <span className="eyebrow">Honest scope</span>
                <h2>An interpretation aid for qualified reviewers</h2>
                <p>
                  Rubric Lens is useful for reading a complex rubric, preparing
                  consistent explanation language and surfacing inconsistencies.
                  It is not an assessment engine, and approval is not a claim that a
                  grade has been determined.
                </p>
              </div>
              <div className="tech-badges">
                <Pill tone="success">Rule-based extraction</Pill>
                <Pill tone="success">Source fingerprint</Pill>
                <Pill tone="success">Human review gate</Pill>
                <Pill tone="success">No final grade</Pill>
              </div>
            </div>
          </section>
        </div>

        <aside className="how-aside">
          <section className="panel compact-panel">
            <BookOpenCheck size={20} aria-hidden="true" />
            <h2>In one sentence</h2>
            <p>
              Rubric Lens turns a rubric into an inspectable map and draft
              explanations, flags internal inconsistencies, and requires a named
              human to approve any explanatory use.
            </p>
            <Link to="/" className="button button-primary">
              Analyze a rubric <ArrowRight size={15} />
            </Link>
          </section>
          <section className="panel compact-panel">
            <ShieldCheck size={20} aria-hidden="true" />
            <h2>Best source material</h2>
            <ul className="check-list">
              <li>Explicit criterion points and weights.</li>
              <li>At least one example per criterion.</li>
              <li>Level descriptors that name observable performance.</li>
              <li>A declared total that matches the criteria.</li>
            </ul>
          </section>
          <section className="panel compact-panel">
            <FileSearch size={20} aria-hidden="true" />
            <h2>Where to start</h2>
            <p className="fine-print">
              Load the clean biology sample to see a full review flow, then try the
              mismatch sample to see critical flags block approval.
            </p>
            <Link to="/analyses" className="text-link">
              Browse saved analyses <ArrowRight size={14} />
            </Link>
          </section>
        </aside>
      </div>
    </>
  )
}
