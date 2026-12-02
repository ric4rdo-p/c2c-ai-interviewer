import greeting from "../../assets/cody-01-greeting.svg";
import speaking from "../../assets/cody-02-speaking.svg";
import yourTurn from "../../assets/cody-03-your-turn.svg";
import listening from "../../assets/cody-04-listening.svg";
import thinking from "../../assets/cody-05-thinking.svg";
import followUp from "../../assets/cody-06-follow-up.svg";
import transition from "../../assets/cody-08-transition.svg";
import wrapUp from "../../assets/cody-09-wrap-up.svg";
import trouble from "../../assets/cody-10-trouble.svg";

/** What Cody, the interviewer, is doing right now. Each mood has a sprite and a short line. */
export type CodyMood =
  | "greeting"
  | "speaking"
  | "follow-up"
  | "your-turn"
  | "listening"
  | "thinking"
  | "transition"
  | "wrap-up"
  | "trouble";

export const CODY: Record<CodyMood, { sprite: string; line: string }> = {
  greeting: {
    sprite: greeting,
    line: "Hi, I’m Cody. I’ll be your interviewer today.",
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
  /** True for a moment after a new question appears, while Cody "asks" it. */
  asking: boolean;
  firstQuestion: boolean;
  followUp: boolean;
  typing: boolean;
};

/** Pick Cody's mood. Earlier checks win: an error beats everything, the end beats a
 * transition, and so on down to waiting for the student to start typing. */
export function codyMood(state: MoodInput): CodyMood {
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
