import { formatScore, rubricAreas, sampleInterviews } from "./sampleData";

// Oldest first, so each row reads left to right as progress.
const interviews = [...sampleInterviews].reverse();

export function ScoresTable() {
  return (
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
  );
}
