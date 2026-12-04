import { Link } from 'react-router-dom'
import { ArrowLeft, Compass } from 'lucide-react'

export default function NotFound() {
  return (
    <section className="not-found panel">
      <span className="empty-icon" aria-hidden="true">
        <Compass size={26} />
      </span>
      <span className="eyebrow">404</span>
      <h1>That page is outside the lens.</h1>
      <p>
        The link may be out of date. Return to the rubric workspace or browse the
        saved analysis library.
      </p>
      <div className="not-found-actions">
        <Link to="/" className="button button-primary">
          <ArrowLeft size={15} /> Back to the workspace
        </Link>
        <Link to="/analyses" className="button button-secondary">
          Saved analyses
        </Link>
      </div>
    </section>
  )
}
