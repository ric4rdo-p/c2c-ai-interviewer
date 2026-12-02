import {
  MAX_SCORE,
  formatScore,
  interviewScore,
  sampleInterviews,
} from "./sampleData";

export function PastInterviews() {
  return (
    <ul className="dash-list">
      {sampleInterviews.map((interview) => (
        <li key={interview.id} className="dash-card dash-panel">
          <div className="dash-row-heading">
            <h2>{interview.title}</h2>
            <strong>
              {formatScore(interviewScore(interview))} / {MAX_SCORE}
            </strong>
          </div>
          <p className="dash-muted">
            {interview.date} · {interview.questions} questions
          </p>
          <dl className="dash-glow-grow">
            <dt>Glow</dt>
            <dd>{interview.glow}</dd>
            <dt>Grow</dt>
            <dd>{interview.grow}</dd>
          </dl>
          <details>
            <summary>See your words</summary>
            <blockquote>“{interview.quote}”</blockquote>
          </details>
        </li>
      ))}
    </ul>
  );
}
