import {
  areaAverage,
  formatScore,
  rubricAreas,
  sampleInterviews,
} from "./sampleData";
import { ScoreBar } from "./ScoreBar";

// Oldest first, so each row reads left to right as progress.
const interviews = [...sampleInterviews].reverse();

export function MyScores() {
  return (
    <div className="dash-panels">
      <section className="dash-card dash-panel" aria-labelledby="average">
        <h2 id="average">Average by rubric area</h2>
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
      <section className="dash-card dash-panel" aria-labelledby="over-time">
        <h2 id="over-time">Scores over time</h2>
        <table className="dash-table">
          <thead>
            <tr>
              <th scope="col">Area</th>
              {interviews.map((interview) => (
                <th scope="col" key={interview.id}>
                  {interview.date}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rubricAreas.map((area) => (
              <tr key={area.id}>
                <th scope="row">{area.label}</th>
                {interviews.map((interview) => (
                  <td key={interview.id}>
                    {formatScore(interview.scores[area.id])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
