import {
  MAX_SCORE,
  areaAverage,
  formatScore,
  interviewScore,
  overallAverage,
  rubricAreas,
  sampleInterviews,
  sampleInterviewsLeftToday,
  samplePracticeDays,
} from "./sampleData";
import { ScoreBar } from "./ScoreBar";
import { ScoreTrend } from "./ScoreTrend";

export function HomeView() {
  const [latest, previous] = sampleInterviews;
  const change = interviewScore(latest) - interviewScore(previous);
  const weakest = rubricAreas.reduce((low, area) =>
    areaAverage(area.id) < areaAverage(low.id) ? area : low,
  );

  return (
    <>
      <div className="dash-stats">
        <div className="dash-card">
          <p className="dash-label">Average rubric score</p>
          <p className="dash-stat">
            {formatScore(overallAverage())}
            <span> / {MAX_SCORE}</span>
          </p>
          <p className={change >= 0 ? "dash-note dash-up" : "dash-note"}>
            {change >= 0 ? "▲" : "▼"} {formatScore(Math.abs(change))} since last
            attempt
          </p>
        </div>
        <div className="dash-card">
          <p className="dash-label">Practice streak</p>
          <p className="dash-stat">
            {samplePracticeDays}
            <span> days</span>
          </p>
          <p className="dash-note">
            {sampleInterviewsLeftToday} interview available today
          </p>
        </div>
        <div className="dash-card">
          <p className="dash-label">Weakest area</p>
          <p className="dash-stat dash-stat-text">{weakest.long}</p>
          <p className="dash-note">
            {formatScore(areaAverage(weakest.id))} / {MAX_SCORE} average
          </p>
        </div>
      </div>

      <div className="dash-panels">
        <section className="dash-card dash-panel" aria-labelledby="recent">
          <h2 id="recent">Recent interviews</h2>
          <ul className="dash-rows">
            {sampleInterviews.map((interview) => (
              <li key={interview.id}>
                <span>
                  {interview.title} · {interview.date}
                </span>
                <strong>
                  {formatScore(interviewScore(interview))} / {MAX_SCORE}
                </strong>
              </li>
            ))}
          </ul>
        </section>
        <section className="dash-card dash-panel" aria-labelledby="by-area">
          <h2 id="by-area">Scores by rubric area</h2>
          <div className="dash-bars">
            {rubricAreas.map((area) => (
              <ScoreBar
                key={area.id}
                label={area.label}
                score={areaAverage(area.id)}
              />
            ))}
          </div>
        </section>
      </div>

      <section className="dash-card dash-panel" aria-labelledby="trend">
        <h2 id="trend">Rubric scores over time</h2>
        <ScoreTrend />
      </section>
    </>
  );
}
