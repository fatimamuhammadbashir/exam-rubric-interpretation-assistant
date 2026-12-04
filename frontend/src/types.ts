export interface ApiErrorShape {
  error: {
    type: string
    message: string
    field?: string
    details?: unknown
  }
}

export interface AnalysisCounts {
  saved_analyses: number
  pending_reviews: number
  approved_analyses: number
  other_reviews: number
}

export interface HealthResponse extends AnalysisCounts {
  status: string
  service: string
  version: string
}

export interface SampleRubric {
  id: string
  filename: string
  format: string
  exam_id: string
  exam_title: string
  subject: string
  grade_level: string
  instructions: string
  criteria_count: number
  declared_total_points: number | null
  critical_flag_count: number
  warning_flag_count: number
  approval_blocked: boolean
}

export interface RubricSource {
  name: string
  format: string
}

export interface Exam {
  exam_id: string
  title: string
  subject: string
  grade_level: string
  total_points: number | null
  passing_points?: number | null
  instructions?: string
  source?: string
}

export interface CriterionLevel {
  label: string
  points: number | null
  descriptor: string
}

export interface Criterion {
  index: number
  criterion_id: string
  criterion_id_source: string
  title: string
  description: string
  max_points: number | null
  declared_weight_present: boolean
  declared_weight_percent: number | null
  computed_weight_percent: number | null
  weight_percent: number | null
  weight_source: string
  levels: CriterionLevel[]
  examples: string[]
  common_errors: string[]
}

export interface Rubric {
  schema_version: string
  exam: Exam
  criteria: Criterion[]
  source: RubricSource
}

export interface SampleRubricDetail extends SampleRubric {
  content: string
  rubric: Rubric
}

export interface Meta {
  service: string
  app: string
  version: string
  input: {
    allowed_extensions: string[]
    max_file_bytes: number
  }
  validation: {
    weight_tolerance_percent: number
  }
  review: {
    decisions: string[]
    approval_scope: string
    final_grade: null
  }
  samples: SampleRubric[]
  counts: AnalysisCounts
}

export interface MismatchFlag {
  code: string
  severity: 'critical' | 'warning'
  scope: 'exam' | 'criterion'
  criterion_id: string | null
  criterion_index: number | null
  message: string
  evidence: Record<string, unknown>
  requires_human_review: boolean
}

export interface Mismatches {
  flags: MismatchFlag[]
  critical_count: number
  warning_count: number
  total_count: number
  flag_codes: string[]
  has_critical: boolean
  approval_blocked: boolean
  requires_human_review: boolean
  weight_tolerance_percent: number
  summary: string
}

export interface AnalysisSummaryFigures {
  exam_id: string
  exam_title: string
  criteria_count: number
  declared_total_points: number | null
  criteria_total_points: number
  points_difference: number | null
  declared_weight_total: number | null
  computed_weight_total: number
  example_count: number
  missing_example_count: number
  critical_flag_count: number
  warning_flag_count: number
  review_required: boolean
  final_grade: null
}

export interface FullCreditLevel {
  status: string
  label: string | null
  points: number | null
  descriptor: string | null
}

export interface ScoringLevel {
  label: string
  points: number | null
  descriptor: string
}

export interface ExplanationDraft {
  draft_id: string
  criterion_id: string
  criterion_index: number
  criterion_title: string
  status: string
  human_review_required: boolean
  approved_for_use: boolean
  final_grade: null
  grade_assigned: boolean
  points: number | null
  declared_weight_percent: number | null
  computed_weight_percent: number | null
  weight_note: string
  rubric_description: string
  teaching_summary: string
  full_credit_level: FullCreditLevel
  scoring_levels: ScoringLevel[]
  examples: string[]
  example_status: string
  common_errors: string[]
  review_flag_codes: string[]
  rule_note: string
  source_integrity: {
    points: number | null
    declared_weight_percent: number | null
    computed_weight_percent: number | null
    level_count: number
    example_count: number
  }
  student_explanation_markdown: string
}

export interface Explanations {
  status: string
  human_review_required: boolean
  approved_for_use: boolean
  final_grade: null
  grade_assigned: boolean
  policy: string
  draft_count: number
  drafts: ExplanationDraft[]
  approved_by?: string | null
  approved_at_utc?: string | null
}

export interface ChecklistItem {
  item_id: string
  scope: 'exam' | 'criterion'
  criterion_id: string | null
  criterion_index: number | null
  action: string
  evidence: string
  status: string
  checked: boolean
  reviewer: string | null
  note: string
  flag_codes: string[]
}

export interface Checklist {
  status: string
  instructions: string
  review_gate: string
  approval_blocked: boolean
  reviewer: string | null
  reviewed_at_utc: string | null
  counts: {
    total: number
    action_required: number
    verify: number
    checked: number
  }
  items: ChecklistItem[]
}

export interface Review {
  status: 'pending_human_review' | 'approved' | 'changes_requested' | 'rejected'
  decision: 'approved' | 'changes_requested' | 'rejected' | null
  reviewer: string | null
  reviewed_at_utc: string | null
  note: string
  critical_flag_count?: number
  warning_flag_count?: number
  flag_codes: string[]
  acknowledged_warning_codes?: string[]
  approval_scope: string
  final_grade: null
}

export interface Grading {
  final_grade: null
  grades_assigned: false
  human_review_required: true
  policy: string
}

export interface HistoryEntry {
  timestamp_utc: string
  action: string
  actor: string
  decision?: string
  review_status?: string
  note?: string
  final_grade: null
}

export interface Analysis {
  schema_version: string
  analysis_id: string
  status: string
  generated_at_utc: string
  assistant: {
    name: string
    version: string
    method: string
  }
  rubric_fingerprint: string
  rubric: Rubric
  summary: AnalysisSummaryFigures
  mismatches: Mismatches
  explanations: Explanations
  checklist: Checklist
  review: Review
  grading: Grading
  history: HistoryEntry[]
  limitations: string[]
}

export interface AnalysisSummary {
  analysis_id: string
  exam_id: string
  exam_title: string
  subject: string
  grade_level: string
  source_name: string
  criteria_count: number
  declared_total_points: number | null
  criteria_total_points: number
  critical_flag_count: number
  warning_flag_count: number
  approval_blocked: boolean
  draft_count: number
  checklist_total: number
  checklist_checked: number
  review_status: Review['status']
  review_decision: Review['decision']
  reviewer: string | null
  reviewed_at_utc: string | null
  generated_at_utc: string
  status: string
}

export interface SavedPaths {
  json: string
  review?: string
}

export interface AnalyzeResponse {
  analysis: Analysis
  markdown: string
  saved: SavedPaths
}

export interface AnalysesResponse {
  count: number
  analyses: AnalysisSummary[]
}

export interface ReviewRequest {
  reviewer: string
  decision: 'approved' | 'changes_requested' | 'rejected'
  note: string
}
