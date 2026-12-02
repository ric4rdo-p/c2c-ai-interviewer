import { MAX_SCORE, formatScore } from "./sampleData";

type Props = { label: string; score: number };

export function ScoreBar({ label, score }: Props) {
  return (
    <div className="dash-bar">
      <span className="dash-bar-label">{label}</span>
      <div
        className="dash-bar-track"
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={MAX_SCORE}
        aria-valuenow={Number(formatScore(score))}
      >
        <div
          className="dash-bar-fill"
          style={{ width: `${(score / MAX_SCORE) * 100}%` }}
        />
      </div>
      <span>{formatScore(score)}</span>
    </div>
  );
}
