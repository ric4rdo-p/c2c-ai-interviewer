import { useEffect, useRef, useState, type CSSProperties } from "react";
import logo from "../assets/c2c-logo.svg";
import { QuestionStage } from "../features/interview/QuestionStage";
import { kiriMood } from "../features/interview/kiri";
import { LoginForm } from "../features/login/LoginForm";
import { ResumeCheck } from "../features/resume/ResumeCheck";
import {
  ApiError,
  getFeedback,
  getSession,
  getMe,
  logout,
  startInterview,
  setResumeOpener,
  submitAnswer,
} from "../lib/api";
import type {
  FeedbackResponse,
  NextItem,
  ResumeTopic,
} from "../types/interview";

type Phase = "loading" | "welcome" | "resume" | "interview" | "feedback";
type Question = { text: string; kind: NextItem["type"] };

type Level = FeedbackResponse["feedback"]["dimensions"][number]["level"];

const MAX_ANSWER_LENGTH = 5000;
// The counter only appears near the limit, where it helps.
const SHOW_COUNTER_FROM = MAX_ANSWER_LENGTH - 1000;
const LOGIN_ENDED = "Your login has ended. Please log in again.";

// Transition timing: long enough to read Kiri's line. These pauses aren't motion, so they stay
// for people who turn motion off; only the wipe animations stop (see styles.css).
const ASK_MS = 1800; // Kiri "asks" a new question before showing "your turn"
const BETWEEN_MS = 1800; // the answered question wipes out and Kiri thanks the student
const WRAP_MS = 2000; // Kiri's wrap-up before the feedback page

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

type FeedbackQuestion = FeedbackResponse["feedback"]["questions"][number];

function QuestionCaption({ question }: { question?: FeedbackQuestion }) {
  if (!question) return null;
  return (
    <>
      <strong>
        Question {question.number}
        {question.kind === "follow_up" ? " follow-up" : ""}
      </strong>
      {" · "}
      {question.text}
      <br />
    </>
  );
}

function App() {
  const [phase, setPhase] = useState<Phase>("loading");
  const [userId, setUserId] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [question, setQuestion] = useState<Question | null>(null);
  // Counts questions (not follow-ups) shown on this page; null when resuming mid-interview.
  const [questionNumber, setQuestionNumber] = useState<number | null>(null);
  const [questionKey, setQuestionKey] = useState(0);
  const [asking, setAsking] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [ending, setEnding] = useState(false);
  const [answer, setAnswer] = useState("");
  const [turnCount, setTurnCount] = useState(0);
  const [feedback, setFeedback] = useState<FeedbackResponse["feedback"] | null>(
    null,
  );
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const interruptedAnswer = useRef<{
    sessionId: string;
    turn: number;
    text: string;
  } | null>(null);
  const answerRef = useRef<HTMLTextAreaElement>(null);

  // A page refresh keeps the login: the browser still holds the cookie.
  useEffect(() => {
    getMe()
      .then((me) => setUserId(me?.user_id ?? null))
      .catch(() => setUserId(null))
      .finally(() => setPhase("welcome"));
  }, []);

  // Each new question: Kiri asks it for a moment, then it's the student's turn.
  useEffect(() => {
    if (phase !== "interview" || !questionKey) return;
    answerRef.current?.focus();
    setAsking(true);
    const timer = setTimeout(() => setAsking(false), ASK_MS);
    return () => clearTimeout(timer);
  }, [phase, questionKey]);

  function showQuestion(next: NextItem, number: number | null) {
    setQuestion({ text: next.text ?? "", kind: next.type });
    setQuestionNumber(number);
    setQuestionKey((key) => key + 1);
  }

  /** A 401 means the login ended (expired, logged out elsewhere, or its access code was
   * removed): go back to the login form. Anything else is shown where it happened. */
  function handleError(reason: unknown, fallback: string) {
    if (reason instanceof ApiError && reason.status === 401) {
      if (phase === "interview" && answer.trim()) {
        interruptedAnswer.current = {
          sessionId,
          turn: turnCount,
          text: answer,
        };
      }
      reset();
      setUserId(null);
      setError(LOGIN_ENDED);
      return;
    }
    setError(reason instanceof Error ? reason.message : fallback);
  }

  async function begin() {
    setBusy(true);
    setError("");
    try {
      const pending = sessionStorage.getItem("pendingInterview");
      let saved;
      if (pending) {
        try {
          saved = await getSession(pending);
        } catch (reason) {
          if (!(reason instanceof ApiError && reason.status === 404))
            throw reason;
          sessionStorage.removeItem("pendingInterview");
        }
      }
      const result = saved
        ? { ...saved, next: saved.current }
        : await startInterview();
      const draft = interruptedAnswer.current;
      const restoreDraft =
        draft?.sessionId === result.session_id &&
        draft.turn === result.turn_count;
      if (restoreDraft) setAnswer(draft.text);
      interruptedAnswer.current = null;
      setSessionId(result.session_id);
      setTurnCount(result.turn_count);
      if (result.state === "complete") {
        await showFeedback(result.session_id);
      } else if (
        result.state === "awaiting_feedback" ||
        result.state === "scoring"
      ) {
        await showFeedback(result.session_id);
      } else {
        if (result.next) {
          showQuestion(result.next, result.turn_count === 0 ? 1 : null);
        }
        // A new interview starts with the resume check; a resumed one goes straight back in.
        setPhase(
          result.turn_count === 0 && !restoreDraft ? "resume" : "interview",
        );
      }
    } catch (reason) {
      handleError(reason, "Couldn’t start the interview. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function continueFromResume(topic: ResumeTopic | null) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      if (topic) {
        const next = await setResumeOpener(sessionId, topic);
        showQuestion(next, 1);
      }
      setPhase("interview");
    } catch (reason) {
      handleError(reason, "Couldn’t load the opening question. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function showFeedback(id: string) {
    setPhase("feedback");
    setFeedback(null);
    const result = await getFeedback(id);
    setFeedback(result.feedback);
    sessionStorage.removeItem("pendingInterview");
  }

  function loggedIn(id: string) {
    setUserId(id);
    void begin();
  }

  async function logOut() {
    interruptedAnswer.current = null;
    sessionStorage.removeItem("pendingInterview");
    try {
      await logout();
    } catch {
      // The login is ended on this page either way; the cookie expires on its own.
    }
    reset();
    setUserId(null);
  }

  async function retryFeedback() {
    if (!sessionId) return;
    setBusy(true);
    setError("");
    try {
      await showFeedback(sessionId);
    } catch (reason) {
      handleError(reason, "Feedback couldn’t load. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function sendAnswer() {
    const text = answer.trim();
    if (!text || !sessionId || busy) return;
    setBusy(true);
    setError("");
    try {
      sessionStorage.setItem("pendingInterview", sessionId);
      let result;
      let hasPreview = false;
      try {
        result = await submitAnswer(sessionId, text, turnCount, (text) => {
          hasPreview = Boolean(text);
          setPreview(text);
        });
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 401) throw reason;
        const saved = await getSession(sessionId);
        if (saved.turn_count === turnCount && saved.state === "in_progress")
          throw reason;
        result = {
          state: saved.state,
          turn_count: saved.turn_count,
          next: saved.current ?? {
            type: "end" as const,
            text: null,
            question_id: null,
          },
        };
      }
      setAnswer("");
      setTurnCount(result.turn_count);
      setPreview("");
      if (result.next.type === "end" || result.state === "awaiting_feedback") {
        setEnding(true);
        await pause(WRAP_MS);
        setEnding(false);
        await showFeedback(sessionId);
        return;
      }
      if (!hasPreview) {
        setLeaving(true);
        await pause(BETWEEN_MS);
      }
      showQuestion(
        result.next,
        questionNumber === null || result.turn_count !== turnCount + 1
          ? null
          : questionNumber + Number(result.next.type === "question"),
      );
      setLeaving(false);
    } catch (reason) {
      handleError(reason, "Your answer didn’t go through. Try again.");
    } finally {
      setPreview("");
      setBusy(false);
    }
  }

  function reset() {
    setPhase("welcome");
    setSessionId("");
    setQuestion(null);
    setQuestionNumber(null);
    setLeaving(false);
    setEnding(false);
    setPreview("");
    setAnswer("");
    setFeedback(null);
    setTurnCount(0);
    setError("");
  }

  return (
    <div className="page-shell">
      <header className="topbar">
        <a
          className="brand"
          href="#home"
          onClick={(event) => {
            event.preventDefault();
            reset();
          }}
        >
          <img src={logo} alt="Code2College" width={169} height={30} />
          <span>Interview practice</span>
        </a>
        {userId && (
          <div className="account">
            <span>Logged in as {userId}</span>
            <button
              className="link-button"
              type="button"
              onClick={() => void logOut()}
            >
              Log out
            </button>
          </div>
        )}
      </header>

      <main>
        {phase === "welcome" && (
          <section className="welcome-layout" aria-labelledby="welcome-title">
            <div className="welcome-copy">
              <h1 id="welcome-title">
                Practice your internship interview before the real one.
              </h1>
              <p className="intro">
                There’s no timer, and your scores are never used for internship
                placement.
              </p>
            </div>
            <figure className="welcome-steps">
              <figcaption>How it works, with an example</figcaption>
              <ol className="steps">
                <li className="reveal" style={{ "--i": 0 } as CSSProperties}>
                  <span className="step-label">1. You get a question</span>
                  <p>
                    Tell me about a time you were stuck on a bug or problem.
                    What did you do?
                  </p>
                </li>
                <li className="reveal" style={{ "--i": 1 } as CSSProperties}>
                  <span className="step-label">
                    2. The interviewer may follow up
                  </span>
                  <p>What did you learn from that, for next time?</p>
                </li>
                <li className="reveal" style={{ "--i": 2 } as CSSProperties}>
                  <span className="step-label">
                    3. Feedback quotes your answers
                  </span>
                  <p>Answer structure: solid</p>
                  <blockquote>
                    “I printed the values at each step until I found where it
                    broke.”
                  </blockquote>
                </li>
              </ol>
            </figure>
            {userId ? (
              <div className="start-card">
                <h2>Ready when you are</h2>
                <p className="field-hint">You’re logged in as {userId}.</p>
                <button
                  className="button button-wide"
                  type="button"
                  onClick={() => void begin()}
                  disabled={busy}
                >
                  {busy ? "Starting…" : "Start interview"}
                </button>
                {error && (
                  <p className="error-message" role="alert">
                    {error}
                  </p>
                )}
              </div>
            ) : (
              <LoginForm onLoggedIn={loggedIn} notice={error} />
            )}
          </section>
        )}

        {phase === "resume" && (
          <>
            <ResumeCheck starting={busy} onContinue={continueFromResume} />
            {error && <p role="alert">{error}</p>}
          </>
        )}

        {phase === "interview" && question && (
          <section
            className="interview-layout"
            aria-labelledby="interview-title"
          >
            <h1 id="interview-title" className="visually-hidden">
              Practice interview
            </h1>
            <QuestionStage
              mood={kiriMood({
                error: Boolean(error),
                ending,
                leaving,
                busy,
                asking,
                firstQuestion: questionNumber === 1,
                followUp: question.kind === "follow_up",
                typing: Boolean(answer.trim()),
              })}
              label={
                preview
                  ? "Interviewer"
                  : question.kind === "follow_up"
                    ? "Follow-up"
                    : questionNumber
                      ? `Question ${questionNumber}`
                      : "Question"
              }
              text={preview || question.text}
              questionKey={questionKey}
              leaving={leaving}
            />
            <form
              className="answer-panel"
              onSubmit={(event) => {
                event.preventDefault();
                void sendAnswer();
              }}
            >
              <label htmlFor="answer">Your answer</label>
              <textarea
                id="answer"
                ref={answerRef}
                disabled={busy}
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                maxLength={MAX_ANSWER_LENGTH}
                placeholder="For a story question, say what happened, what you did, and how it turned out."
                rows={4}
                required
              />
              <div className="answer-footer">
                <span>
                  {answer.length >= SHOW_COUNTER_FROM &&
                    `${answer.length.toLocaleString()} / ${MAX_ANSWER_LENGTH.toLocaleString()}`}
                </span>
                <button
                  className="button"
                  type="submit"
                  disabled={busy || !answer.trim()}
                >
                  {busy ? "Sending…" : "Send answer"}
                </button>
              </div>
              {error && (
                <p className="error-message" role="alert">
                  {error}
                </p>
              )}
            </form>
          </section>
        )}

        {phase === "feedback" && (
          <section className="feedback-layout" aria-labelledby="feedback-title">
            {!feedback ? (
              <div className="feedback-heading">
                <h1 id="feedback-title">Getting your feedback</h1>
                <p>This can take a few seconds.</p>
                {error && (
                  <>
                    <p className="error-message" role="alert">
                      {error}
                    </p>
                    <button
                      className="button"
                      onClick={() => void retryFeedback()}
                      disabled={busy}
                    >
                      {busy ? "Loading…" : "Load feedback again"}
                    </button>
                  </>
                )}
              </div>
            ) : (
              <>
                <div className="feedback-heading">
                  <h1 id="feedback-title">Your feedback</h1>
                  <p>
                    Thanks for the conversation. That wraps up the interview.
                  </p>
                </div>
                <div className="score-list">
                  {(["glows", "grows"] as const).map((kind) => (
                    <section key={kind} className="score-card">
                      <h2>{kind === "glows" ? "Glows" : "Grows"}</h2>
                      {feedback[kind]?.length ? (
                        <ul className="feedback-points">
                          {feedback[kind].map((item) => (
                            <li key={item.text}>
                              {item.text}
                              <details>
                                <summary>
                                  Question{" "}
                                  {feedback.questions[item.turn_index].number}
                                  {feedback.questions[item.turn_index].kind ===
                                  "follow_up"
                                    ? " follow-up"
                                    : ""}
                                </summary>
                                <p>
                                  {feedback.questions[item.turn_index].text}
                                </p>
                                {item.quote && (
                                  <blockquote>“{item.quote}”</blockquote>
                                )}
                              </details>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p>
                          {kind === "glows"
                            ? "There isn’t enough repeated evidence to highlight a consistent strength yet."
                            : "No specific next step was recorded for this interview."}
                        </p>
                      )}
                    </section>
                  ))}
                </div>
                <section
                  className="score-list"
                  aria-labelledby="rubric-heading"
                >
                  <h2 id="rubric-heading">Skill breakdown</h2>
                  {feedback.dimensions.map((item, index) => (
                    <article
                      className="score-card reveal"
                      key={item.dimension}
                      style={{ "--i": index } as CSSProperties}
                    >
                      <div className="score-heading">
                        <h3>{dimensionLabel(item.dimension)}</h3>
                        <LevelMeter level={item.level} />
                      </div>
                      {item.evidence.map((evidence, index) => (
                        <blockquote key={`${evidence.turn_index}-${index}`}>
                          <QuestionCaption
                            question={feedback.questions?.[evidence.turn_index]}
                          />
                          “{evidence.quote}”
                        </blockquote>
                      ))}
                    </article>
                  ))}
                  {feedback.dimensions.length === 0 && (
                    <p className="score-empty">
                      There are no rubric scores for this interview.
                    </p>
                  )}
                </section>
                {feedback.note && (
                  <details className="feedback-note">
                    <summary>Coaching by question</summary>
                    {feedback.note
                      .split(/\n(?=Turn \d+: )/)
                      .map((note, index) => {
                        const prefix = /^Turn (\d+): /.exec(note);
                        return (
                          <p key={index}>
                            <QuestionCaption
                              question={
                                prefix
                                  ? feedback.questions[Number(prefix[1]) - 1]
                                  : undefined
                              }
                            />
                            {prefix ? note.slice(prefix[0].length) : note}
                          </p>
                        );
                      })}
                  </details>
                )}
                <button className="button" onClick={reset}>
                  Back to start
                </button>
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

const LEVELS: Level[] = ["developing", "solid", "strong"];

function LevelMeter({ level }: { level: Level }) {
  const filled = LEVELS.indexOf(level) + 1;
  return (
    <span className={`level level-${level}`}>
      <span className="meter" aria-hidden="true">
        {LEVELS.map((name, index) => (
          <span key={name} className={index < filled ? "meter-on" : ""} />
        ))}
      </span>
      {level}
    </span>
  );
}

function dimensionLabel(dimension: string): string {
  const words = dimension.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export default App;
