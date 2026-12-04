import { describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './api'

function response(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response
}

const analyzed = {
  analysis: { analysis_id: 'ANALYSIS-TEST' },
  markdown: '# Rubric Analysis: Test',
  saved: { json: 'analyses/ANALYSIS-TEST.json' },
}

describe('Rubric Lens API client', () => {
  it('posts rubric content with the original path header', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(analyzed, 201))
    vi.stubGlobal('fetch', fetchMock)

    const result = await api.analyze({
      content: '{"criteria": []}',
      filename: 'rubric.json',
    })

    expect(result.analysis.analysis_id).toBe('ANALYSIS-TEST')
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/analyze')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({
      'Content-Type': 'application/json',
      'X-Original-Path': '/api/analyze',
    })
  })

  it('encodes an analysis id in review requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(analyzed))
    vi.stubGlobal('fetch', fetchMock)

    await api.review('ANALYSIS 1/unsafe', {
      reviewer: 'Reviewer',
      decision: 'approved',
      note: '',
    })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/analyses/ANALYSIS%201%2Funsafe/review')
    expect(init.headers).toMatchObject({
      'X-Original-Path': '/api/analyses/ANALYSIS%201%2Funsafe/review',
    })
  })

  it('returns a typed API error for a blocked review', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response(
          {
            error: {
              type: 'review_error',
              message: 'Critical mismatches block approval.',
            },
          },
          400,
        ),
      ),
    )

    await expect(
      api.review('ANALYSIS-TEST', {
        reviewer: 'Reviewer',
        decision: 'approved',
        note: '',
      }),
    ).rejects.toBeInstanceOf(ApiError)
  })
})
