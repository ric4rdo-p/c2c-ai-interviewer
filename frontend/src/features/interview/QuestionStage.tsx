import { useEffect } from "react";
import { CODY, type CodyMood } from "./cody";

type Props = {
  mood: CodyMood;
  /** "Question 2", "Follow-up" or just "Question" when the number isn't known. */
  label: string;
  text: string;
  /** Changes for every new question, so its card mounts again and plays the reveal. */
  questionKey: number;
  /** The current card wipes out before the next question comes in. */
  leaving: boolean;
};

/** One big card: Cody on the left, the current question on the right. */
export function QuestionStage({
  mood,
  label,
  text,
  questionKey,
  leaving,
}: Props) {
  const cody = CODY[mood];

  // Load every sprite up front, so switching moods mid-transition never flickers.
  useEffect(() => {
    for (const { sprite } of Object.values(CODY)) new Image().src = sprite;
  }, []);

  return (
    <div className="question-stage">
      <figure className="cody">
        {/* Decorative: the line under Cody says the same thing in words. */}
        <img src={cody.sprite} alt="" width={168} height={168} />
        <figcaption role="status">{cody.line}</figcaption>
      </figure>
      <div className="question-slot" aria-live="polite">
        {mood !== "wrap-up" && (
          <div
            key={questionKey}
            className={`question-card ${leaving ? "question-leave" : "reveal"}`}
          >
            <span className="question-label">{label}</span>
            <h2 className="question-text">{text}</h2>
          </div>
        )}
      </div>
    </div>
  );
}
