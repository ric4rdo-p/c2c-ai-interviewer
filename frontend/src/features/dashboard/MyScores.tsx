import { areaAverage, rubricAreas } from "./sampleData";
import { ScoreBar } from "./ScoreBar";
import { ScoresTable } from "./ScoresTable";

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
        <ScoresTable />
      </section>
    </div>
  );
}
