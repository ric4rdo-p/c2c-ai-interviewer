import { useEffect, useRef, type CSSProperties } from "react";
import { CODY } from "../interview/cody";

const CONFETTI_COLORS = ["#ff914d", "#00aff0", "#0e3b58", "#f2a600", "#ee7fac"];
const CONFETTI_COUNT = 40;

const pieces = Array.from({ length: CONFETTI_COUNT }, (_, i) => ({
  left: (i * 37) % 100,
  delay: ((i * 53) % 100) / 100,
  duration: 2 + ((i * 29) % 12) / 10,
  color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
}));

/** Confetti when the results appear, and Cody riding along the side as the student scrolls. */
export function FeedbackCelebration() {
  const codyRef = useRef<HTMLImageElement>(null);

  useEffect(() => {
    function update() {
      const scrollable =
        document.documentElement.scrollHeight - window.innerHeight;
      const progress = scrollable > 0 ? window.scrollY / scrollable : 0;
      codyRef.current?.style.setProperty(
        "--progress",
        String(Math.min(progress, 1)),
      );
    }
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);

  return (
    <>
      <div className="confetti" aria-hidden="true">
        {pieces.map((piece, i) => (
          <i
            key={i}
            style={
              {
                left: `${piece.left}%`,
                background: piece.color,
                animationDelay: `${piece.delay}s`,
                animationDuration: `${piece.duration}s`,
              } as CSSProperties
            }
          />
        ))}
      </div>
      <img
        ref={codyRef}
        className="feedback-cody"
        src={CODY["wrap-up"].sprite}
        alt=""
        width={110}
        height={110}
      />
    </>
  );
}
