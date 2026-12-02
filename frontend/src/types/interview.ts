export type ResumeTopic = "project" | "service" | "work";
export type TurnType = "question" | "follow_up" | "end";
export type SessionState =
  | "created"
  | "in_progress"
  | "awaiting_feedback"
  | "scoring"
  | "complete";

export interface NextItem {
  type: TurnType;
  text: string | null;
  question_id: string | null;
}

export interface StartResponse {
  session_id: string;
  resumed: boolean;
  state: SessionState;
  turn_count: number;
  next: NextItem | null;
}

export interface AnswerResponse {
  state: SessionState;
  turn_count: number;
  next: NextItem;
}

export interface FeedbackHighlight {
  text: string;
  turn_index: number;
  quote: string | null;
}

export interface FeedbackResponse {
  session_id: string;
  state: SessionState;
  feedback: {
    can_retry: boolean;
    practice_tips: string[];
    glows: FeedbackHighlight[];
    grows: FeedbackHighlight[];
    questions: Array<{
      number: number;
      kind: "question" | "follow_up";
      text: string;
    }>;
    dimensions: Array<{
      dimension: string;
      level: "developing" | "solid" | "strong";
      evidence: Array<{
        quote: string;
        turn_index: number;
        rationale?: string | null;
      }>;
    }>;
    note: string;
  };
}

export interface ResumeRedactionResponse {
  redacted_text: string;
  pages: number;
  removed: Record<string, number>;
}

export interface LoginResponse {
  user_id: string;
}
