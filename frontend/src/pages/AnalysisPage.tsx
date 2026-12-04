import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { AnalysisView } from '../components/AnalysisView'
import { ErrorState, LoadingState } from '../components/States'
import { useAnalysis } from '../hooks/useApiResources'
import type { AnalyzeResponse } from '../types'

export default function AnalysisPage() {
  const { analysisId = '' } = useParams()
  const resource = useAnalysis(analysisId)
  const [response, setResponse] = useState<AnalyzeResponse | null>(null)

  useEffect(() => {
    if (resource.data) setResponse(resource.data)
  }, [resource.data])

  return (
    <>
      <Link to="/analyses" className="back-link">
        <ArrowLeft size={15} /> All saved analyses
      </Link>

      {resource.loading && !response ? (
        <section className="panel">
          <LoadingState label="Opening the analysis" rows={6} />
        </section>
      ) : resource.error || !response ? (
        <ErrorState
          title="That analysis could not be opened"
          message={
            resource.error ??
            'The analysis was not found. It may have been removed from storage.'
          }
          onRetry={resource.reload}
        />
      ) : (
        <AnalysisView response={response} onReviewed={setResponse} />
      )}
    </>
  )
}
