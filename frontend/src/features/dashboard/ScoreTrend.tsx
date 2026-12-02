import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  MAX_SCORE,
  formatScore,
  rubricAreas,
  sampleInterviews,
} from "./sampleData";
import { ScoresTable } from "./ScoresTable";
import { nearestIndex, pointX, spreadLabels } from "./trendChart";

// Oldest first, so the line reads left to right as progress.
const interviews = [...sampleInterviews].reverse();

const HEIGHT = 280;
const MARGIN = { top: 12, right: 124, bottom: 28, left: 32 };
const LABEL_GAP = 15;
// Keeps the first and last points off the axis and the labels.
const POINT_INSET = 20;
const TICKS = Array.from({ length: MAX_SCORE + 1 }, (_, i) => i);

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(entry.contentRect.width),
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return { ref, width };
}

export function ScoreTrend() {
  const { ref, width } = useWidth();
  const [active, setActive] = useState<number | null>(null);

  const plotWidth = Math.max(width - MARGIN.left - MARGIN.right, 80);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const xs = interviews.map((_, i) =>
    pointX(
      i,
      interviews.length,
      MARGIN.left + POINT_INSET,
      plotWidth - 2 * POINT_INSET,
    ),
  );
  const y = (score: number) =>
    MARGIN.top + plotHeight - (score / MAX_SCORE) * plotHeight;

  const last = interviews[interviews.length - 1];
  const labelYs = spreadLabels(
    rubricAreas.map((area) => y(last.scores[area.id])),
    LABEL_GAP,
    MARGIN.top,
    MARGIN.top + plotHeight,
  );

  function moveTo(clientX: number, left: number) {
    setActive(nearestIndex(clientX - left, xs));
  }

  function onKeyDown(event: KeyboardEvent) {
    const step =
      event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    setActive((current) =>
      Math.min(Math.max((current ?? 0) + step, 0), interviews.length - 1),
    );
  }

  const activeInterview = active === null ? null : interviews[active];
  const tooltipSide =
    active !== null && xs[active] > width / 2 ? "left" : "right";

  return (
    <>
      <ul className="trend-legend">
        {rubricAreas.map((area, index) => (
          <li key={area.id}>
            <span
              className="trend-swatch"
              style={{ background: `var(--series-${index + 1})` }}
            />
            {area.label}
          </li>
        ))}
      </ul>
      <div className="trend" ref={ref}>
        <div
          className="trend-plot"
          tabIndex={0}
          role="group"
          aria-label="Rubric scores over time. Use the left and right arrow keys to compare interviews."
          onKeyDown={onKeyDown}
          onFocus={() =>
            setActive((current) => current ?? interviews.length - 1)
          }
          onBlur={() => setActive(null)}
          onPointerMove={(event) =>
            moveTo(
              event.clientX,
              event.currentTarget.getBoundingClientRect().left,
            )
          }
          onPointerLeave={() => setActive(null)}
        >
          <svg width={width} height={HEIGHT} aria-hidden="true">
            {TICKS.map((tick) => (
              <g key={tick}>
                <line
                  className="trend-grid"
                  x1={MARGIN.left}
                  x2={MARGIN.left + plotWidth}
                  y1={y(tick)}
                  y2={y(tick)}
                />
                <text
                  className="trend-axis"
                  x={MARGIN.left - 8}
                  y={y(tick)}
                  textAnchor="end"
                  dominantBaseline="middle"
                >
                  {tick}
                </text>
              </g>
            ))}
            {interviews.map((interview, i) => (
              <text
                key={interview.id}
                className="trend-axis"
                x={xs[i]}
                y={HEIGHT - 6}
                textAnchor="middle"
              >
                {interview.date}
              </text>
            ))}
            {active !== null && (
              <line
                className="trend-crosshair"
                x1={xs[active]}
                x2={xs[active]}
                y1={MARGIN.top}
                y2={MARGIN.top + plotHeight}
              />
            )}
            {rubricAreas.map((area, index) => {
              const color = `var(--series-${index + 1})`;
              return (
                <g key={area.id}>
                  <polyline
                    className="trend-line"
                    stroke={color}
                    points={interviews
                      .map(
                        (interview, i) =>
                          `${xs[i]},${y(interview.scores[area.id])}`,
                      )
                      .join(" ")}
                  />
                  {interviews.map((interview, i) => (
                    <circle
                      key={interview.id}
                      className="trend-dot"
                      fill={color}
                      cx={xs[i]}
                      cy={y(interview.scores[area.id])}
                      r={active === i ? 5 : 4}
                    />
                  ))}
                  <circle
                    cx={MARGIN.left + plotWidth + 12}
                    cy={labelYs[index]}
                    r={3}
                    fill={color}
                  />
                  <text
                    className="trend-label"
                    x={MARGIN.left + plotWidth + 20}
                    y={labelYs[index]}
                    dominantBaseline="middle"
                  >
                    {area.label} {formatScore(last.scores[area.id])}
                  </text>
                </g>
              );
            })}
          </svg>
          {activeInterview && active !== null && (
            <div
              className="trend-tooltip"
              aria-live="polite"
              style={
                tooltipSide === "right"
                  ? { left: xs[active] + 12 }
                  : { right: width - xs[active] + 12 }
              }
            >
              <strong>{activeInterview.title}</strong>
              <span className="trend-tooltip-date">{activeInterview.date}</span>
              <ul>
                {rubricAreas.map((area, index) => (
                  <li key={area.id}>
                    <span
                      className="trend-swatch"
                      style={{ background: `var(--series-${index + 1})` }}
                    />
                    {area.label}
                    <b>{formatScore(activeInterview.scores[area.id])}</b>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
      <details className="trend-table">
        <summary>View as table</summary>
        <ScoresTable />
      </details>
    </>
  );
}
