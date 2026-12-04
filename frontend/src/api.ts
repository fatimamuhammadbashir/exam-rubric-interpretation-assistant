import type {
  AnalysesResponse,
  AnalysisCounts,
  AnalyzeResponse,
  ApiErrorShape,
  HealthResponse,
  Meta,
  ReviewRequest,
  SampleRubric,
  SampleRubricDetail,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

export class ApiError extends Error {
  type: string
  status: number
  field?: string
  details?: unknown

  constructor(payload: ApiErrorShape['error'], status = 0) {
    super(payload.message)
    this.name = 'ApiError'
    this.type = payload.type
    this.status = status
    this.field = payload.field
    this.details = payload.details
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        'X-Original-Path': path,
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    throw new ApiError(
      {
        type: 'network_error',
        message:
          'Could not reach the local Rubric Lens service. Start it with "python rubrics.py serve-ui" and keep the terminal open.',
      },
      0,
    )
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const errorPayload = (payload as ApiErrorShape | null)?.error
    throw new ApiError(
      errorPayload ?? {
        type: 'request_failed',
        message: `The local service returned status ${response.status}.`,
      },
      response.status,
    )
  }

  return payload as T
}

function jsonBody(payload: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }
}

export const api = {
  health: (signal?: AbortSignal) =>
    request<HealthResponse>('/api/health', { signal }),

  meta: (signal?: AbortSignal) => request<Meta>('/api/meta', { signal }),

  rubrics: (signal?: AbortSignal) =>
    request<{ count: number; rubrics: SampleRubric[] }>('/api/rubrics', {
      signal,
    }),

  rubric: (rubricId: string, signal?: AbortSignal) =>
    request<SampleRubricDetail>(
      `/api/rubrics/${encodeURIComponent(rubricId)}`,
      { signal },
    ),

  analyze: (
    payload: { content: string; filename: string; rubric_id?: string },
    signal?: AbortSignal,
  ) =>
    request<AnalyzeResponse>('/api/analyze', {
      ...jsonBody(payload),
      signal,
    }),

  analyses: (limit = 100, signal?: AbortSignal) =>
    request<AnalysesResponse>(`/api/analyses?limit=${limit}`, { signal }),

  analysis: (analysisId: string, signal?: AbortSignal) =>
    request<AnalyzeResponse>(
      `/api/analyses/${encodeURIComponent(analysisId)}`,
      { signal },
    ),

  review: (
    analysisId: string,
    payload: ReviewRequest,
    signal?: AbortSignal,
  ) =>
    request<AnalyzeResponse>(
      `/api/analyses/${encodeURIComponent(analysisId)}/review`,
      { ...jsonBody(payload), signal },
    ),

  counts: (signal?: AbortSignal) =>
    request<AnalysisCounts>('/api/health', { signal }),
}
