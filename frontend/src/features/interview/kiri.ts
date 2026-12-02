import greeting from "../../assets/kiri-01-greeting.svg";
import speaking from "../../assets/kiri-02-speaking.svg";
import yourTurn from "../../assets/kiri-03-your-turn.svg";
import listening from "../../assets/kiri-04-listening.svg";
import thinking from "../../assets/kiri-05-thinking.svg";
import followUp from "../../assets/kiri-06-follow-up.svg";
import transition from "../../assets/kiri-08-transition.svg";
import wrapUp from "../../assets/kiri-09-wrap-up.svg";
import trouble from "../../assets/kiri-10-trouble.svg";

/** What Kiri, the interviewer, is doing right now. Each mood has a sprite and a short line. */
export type KiriMood =
  | "greeting"
  | "speaking"
  | "follow-up"
  | "your-turn"
  | "listening"
  | "thinking"
  | "transition"
  | "wrap-up"
  | "trouble";

export const KIRI: Record<KiriMood, { sprite: string; line: string }> = {
  greeting: {
    sprite: greeting,
    line: "Hi, I’m Kiri. I’ll be your interviewer today.",
  },
  speaking: { sprite: speaking, line: "Here’s your next question." },
  "follow-up": { sprite: followUp, line: "I’d like to hear a bit more." },
  "your-turn": { sprite: yourTurn, line: "Your turn. Take your time." },
  listening: { sprite: listening, line: "I’m listening." },
  thinking: { sprite: thinking, line: "Reading your answer…" },
  transition: { sprite: transition, line: "Got it, thanks for your answer." },
  "wrap-up": { sprite: wrapUp, line: "That was the last question. Nice work." },
  trouble: { sprite: trouble, line: "Something went wrong on my end." },
};

type MoodInput = {
  error: boolean;
  ending: boolean;
  leaving: boolean;
  busy: boolean;
  /** True for a moment after a new question appears, while Kiri "asks" it. */
  asking: boolean;
  firstQuestion: boolean;
  followUp: boolean;
  typing: boolean;
};

/** Pick Kiri's mood. Earlier checks win: an error beats everything, the end beats a
 * transition, and so on down to waiting for the student to start typing. */
export function kiriMood(state: MoodInput): KiriMood {
  if (state.error) return "trouble";
  if (state.ending) return "wrap-up";
  if (state.leaving) return "transition";
  if (state.busy) return "thinking";
  if (state.asking) {
    if (state.followUp) return "follow-up";
    return state.firstQuestion ? "greeting" : "speaking";
  }
  return state.typing ? "listening" : "your-turn";
}
