import { useRef, type ReactNode } from "react";
import { Crowd } from "./Crowd";
import { Decor, type DecorItem } from "./Decor";
import { useScrollProgress } from "./useScrollProgress";

const sky: DecorItem[] = [
  { kind: "cloud", left: 4, top: 8, delay: 0, size: 150 },
  { kind: "cloud", left: 40, top: 26, delay: -14, size: 110 },
  { kind: "cloud", left: 68, top: 6, delay: -28, size: 180 },
  { kind: "sparkle", left: 47, top: 12, delay: 0, size: 26 },
  { kind: "sparkle", left: 58, top: 42, delay: -0.8, size: 20 },
  { kind: "sparkle", left: 90, top: 30, delay: -1.6, size: 30 },
  { kind: "sparkle", left: 33, top: 46, delay: -2.4, size: 18 },
];

/** The opening scene. It stays pinned while the page scrolls past: hills slide up over each
 * other and the crowd rises out from behind them. CSS reads --p, set by the hook. */
export function HeroStage({ children }: { children: ReactNode }) {
  const section = useRef<HTMLElement>(null);
  useScrollProgress(section);
  return (
    <section className="landing-hero" ref={section}>
      <div className="hero-stage">
        <span className="hero-sun" aria-hidden="true" />
        {sky.map((item) => (
          <Decor key={`${item.kind}-${item.left}`} {...item} />
        ))}
        <svg
          className="hero-hill hill-far"
          viewBox="0 0 1440 300"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path
            d="M0 80C200 20 420 10 640 60S1100 120 1440 40V300H0Z"
            fill="#c9eddd"
          />
        </svg>
        <svg
          className="hero-hill hill-mid"
          viewBox="0 0 1440 300"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path
            d="M0 60C260 110 520 0 800 50S1260 90 1440 30V300H0Z"
            fill="#9fe0c3"
          />
        </svg>
        <Crowd />
        <svg
          className="hero-curve"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path className="hero-curve-line" d="M 0 58 C 28 58 50 66 50 100" />
        </svg>
        <svg
          className="hero-hill hill-front"
          viewBox="0 0 1440 300"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path
            d="M0 70C300 10 560 100 860 50S1250 20 1440 70V300H0Z"
            fill="#61cda6"
          />
        </svg>
        {children}
      </div>
    </section>
  );
}
