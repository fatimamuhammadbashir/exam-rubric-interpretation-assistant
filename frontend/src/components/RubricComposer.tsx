import { useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileUp,
  LoaderCircle,
  ScanSearch,
  ShieldCheck,
} from 'lucide-react'
import { api, ApiError } from '../api'
import type { AnalyzeResponse, Meta } from '../types'
import { downloadText, pluralise } from '../utils'
import { Pill } from './Pill'

export function RubricComposer({
  meta,
  onAnalyzed,
}: {
  meta: Meta
  onAnalyzed: (response: AnalyzeResponse) => void
}) {
  const [content, setContent] = useState('')
  const [filename, setFilename] = useState('pasted-rubric.json')
  const [selected, setSelected] = useState<string | null>(null)
  const [loadingSample, setLoadingSample] = useState<string | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  async function loadSample(id: string) {
    setLoadingSample(id)
    setError(null)
    setNotice(null)
    try {
      const sample = await api.rubric(id)
      setContent(sample.content)
      setFilename(sample.filename)
      setSelected(sample.id)
      setNotice(
        `Loaded ${sample.exam_title}. Interpret it, or edit the source first.`,
      )
    } catch (cause) {
      setError(
        cause instanceof ApiError ? cause.message : 'The sample could not be loaded.',
      )
    } finally {
      setLoadingSample(null)
    }
  }

  async function readFile(file: File | undefined) {
    if (!file) return
    setError(null)
    setNotice(null)
    if (file.size > meta.input.max_file_bytes) {
      setError(
        `That file is ${Math.round(file.size / 1024)} KB. The limit is ${Math.round(
          meta.input.max_file_bytes / 1024,
        )} KB.`,
      )
      return
    }
    try {
      const text = await file.text()
      if (!text.trim()) {
        setError('That file is empty.')
        return
      }
      setContent(text)
      setFilename(file.name)
      setSelected(null)
      setNotice(`Loaded ${file.name}.`)
    } catch {
      setError('That file could not be read as UTF-8 text.')
    } finally {
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  async function analyze() {
    if (!content.trim()) {
      setError('Paste a rubric, choose a file, or load a sample first.')
      return
    }
    if (!filename.trim()) {
      setError('Add a source filename for the audit record.')
      return
    }
    setAnalyzing(true)
    setError(null)
    setNotice(null)
    try {
      const response = await api.analyze({
        content,
        filename: filename.trim(),
        ...(selected ? { rubric_id: selected } : {}),
      })
      onAnalyzed(response)
      setNotice(
        `Analysis ${response.analysis.analysis_id} saved. Review the evidence below.`,
      )
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'The rubric could not be interpreted.',
      )
    } finally {
      setAnalyzing(false)
    }
  }

  return (
    <section className="panel" aria-labelledby="composer-title">
      <div className="panel-head">
        <div>
          <span className="eyebrow">Rubric source</span>
          <h2 id="composer-title">Paste, upload, or start from a sample</h2>
        </div>
        <span className="panel-badge">
          {content.length.toLocaleString('en-GB')} characters
        </span>
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault()
          void analyze()
        }}
      >
        <div className="field">
          <label htmlFor="rubric-content">Rubric text</label>
          <textarea
            id="rubric-content"
            className="lesson-textarea"
            value={content}
            onChange={(event) => {
              setContent(event.target.value)
              setSelected(null)
              setError(null)
            }}
            rows={14}
            placeholder={'Paste a JSON, Markdown or text rubric with criteria, points and descriptors.'}
            spellCheck={false}
          />
          <p className="field-help">
            JSON, Markdown or text · up to{' '}
            {Math.round(meta.input.max_file_bytes / 1024)} KB. The output is
            explanatory and never a grade.
          </p>
        </div>

        <div className="composer-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={() => fileInput.current?.click()}
            disabled={analyzing}
          >
            <FileUp size={16} /> Choose a file
          </button>
          <input
            ref={fileInput}
            id="rubric-file"
            className="visually-hidden"
            type="file"
            accept=".json,.md,.markdown,.txt,application/json,text/markdown,text/plain"
            onChange={(event) => void readFile(event.target.files?.[0])}
          />
          <span className="file-note">
            {meta.input.allowed_extensions.join(' · ')}
          </span>
        </div>

        <div className="field">
          <label htmlFor="rubric-filename">Source filename</label>
          <input
            id="rubric-filename"
            value={filename}
            onChange={(event) => setFilename(event.target.value)}
            maxLength={160}
            placeholder="biology-midterm.json"
          />
        </div>

        {error ? (
          <div className="inline-alert" role="alert">
            <AlertTriangle size={18} aria-hidden="true" />
            <div>
              <strong>That rubric cannot be interpreted yet</strong>
              <p>{error}</p>
            </div>
          </div>
        ) : null}

        {notice && !error ? (
          <div className="inline-note" role="status">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{notice}</span>
          </div>
        ) : null}

        <div className="form-actions">
          <button type="submit" className="button button-primary" disabled={analyzing}>
            {analyzing ? (
              <LoaderCircle size={16} className="spin" aria-hidden="true" />
            ) : (
              <ScanSearch size={16} />
            )}
            {analyzing ? 'Interpreting rubric' : 'Interpret rubric'}
            {!analyzing ? <ArrowRight size={15} /> : null}
          </button>
        </div>
      </form>

      <div className="sample-rail" aria-labelledby="samples-title">
        <div className="sample-rail-head">
          <div>
            <span className="eyebrow">Try it</span>
            <h3 id="samples-title">Sample rubrics</h3>
          </div>
          <span className="muted small">Synthetic · no student data</span>
        </div>
        <div className="sample-grid">
          {meta.samples.map((sample) => (
            <button
              key={sample.id}
              type="button"
              className="sample-card"
              aria-label={`Load sample: ${sample.exam_title}`}
              onClick={() => void loadSample(sample.id)}
              disabled={analyzing || loadingSample !== null}
            >
              <span className="sample-card-top">
                <strong>{sample.exam_title}</strong>
                {loadingSample === sample.id ? (
                  <LoaderCircle size={15} className="spin" aria-hidden="true" />
                ) : (
                  <ArrowRight size={15} aria-hidden="true" />
                )}
              </span>
              <span className="sample-meta">
                {sample.subject} · {sample.grade_level} ·{' '}
                {pluralise(sample.criteria_count, 'criterion', 'criteria')}
              </span>
              <span className="sample-preview">{sample.instructions}</span>
              <span className="sample-flags">
                {sample.approval_blocked ? (
                  <Pill tone="danger">
                    {pluralise(sample.critical_flag_count, 'critical flag')}
                  </Pill>
                ) : sample.warning_flag_count > 0 ? (
                  <Pill tone="warning">
                    {pluralise(sample.warning_flag_count, 'warning')}
                  </Pill>
                ) : (
                  <Pill tone="success">
                    <ShieldCheck size={11} aria-hidden="true" /> Clean source
                  </Pill>
                )}
              </span>
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}

export function downloadAnalysisMarkdown(response: AnalyzeResponse) {
  downloadText(
    `${response.analysis.analysis_id}.md`,
    response.markdown,
    'text/markdown;charset=utf-8',
  )
}
