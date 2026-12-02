import { useEffect, useRef, useState, type CSSProperties } from "react";
import logo from "../assets/c2c-logo.svg";
import { QuestionStage } from "../features/interview/QuestionStage";
import { Dashboard } from "../features/dashboard/Dashboard";
import { codyMood } from "../features/interview/cody";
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

type Phase =
  | "loading"
  | "welcome"
  | "dashboard"
  | "resume"
  | "interview"
  | "feedback";
type Question = { text: string; kind: NextItem["type"] };

type Level = FeedbackResponse["feedback"]["dimensions"][number]["level"];

const MAX_ANSWER_LENGTH = 5000;
// The counter only appears near the limit, where it helps.
const SHOW_COUNTER_FROM = MAX_ANSWER_LENGTH - 1000;
const LOGIN_ENDED = "Your login has ended. Please log in again.";

// This only changes the avatar; typing is available as soon as the question arrives.
const ASK_MS = 1800;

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
  const [nextDraft, setNextDraft] = useState("");
  const nextDraftRef = useRef("");
  const [answer, setAnswer] = useState("");
  const [turnCount, setTurnCount] = useState(0);
  const [feedback, setFeedback] = useState<FeedbackResponse["feedback"] | null>(
    null,
  );
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const draftingNext = busy && preview.endsWith("?");
  const interruptedAnswer = useRef<{
    sessionId: string;
    turn: number;
    text: string;
  } | null>(null);
  const answerRef = useRef<HTMLTextAreaElement>(null);

  // A page refresh keeps the login: the browser still holds the cookie.
  useEffect(() => {
    getMe()
      .then((me) => {
        setUserId(me?.user_id ?? null);
        setPhase(me ? "dashboard" : "welcome");
      })
      .catch(() => {
        setUserId(null);
        setPhase("welcome");
      });
  }, []);

  // Each new question: Cody asks it for a moment, then it's the student's turn.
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

  async function continueFromResume(
    topic: ResumeTopic | null,
    resumeText?: string,
  ) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      if (topic || resumeText) {
        const next = await setResumeOpener(sessionId, topic, resumeText);
        showQuestion(next, 1);
      }
      setPhase("interview");
    } catch (reason) {
      handleError(reason, "Couldn’t load the opening question. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function showFeedback(id: string, retryMissing = false) {
    setPhase("feedback");
    if (!retryMissing) setFeedback(null);
    const result = await getFeedback(id, retryMissing);
    setFeedback(result.feedback);
    if (!result.feedback.can_retry)
      sessionStorage.removeItem("pendingInterview");
  }

  function loggedIn(id: string) {
    setUserId(id);
    setError("");
    setPhase("dashboard");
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
      await showFeedback(sessionId, Boolean(feedback?.can_retry));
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
      nextDraftRef.current = "";
      setNextDraft("");
      try {
        result = await submitAnswer(sessionId, text, turnCount, (text) => {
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
      setAnswer(nextDraftRef.current);
      setTurnCount(result.turn_count);
      setPreview("");
      if (result.next.type === "end" || result.state === "awaiting_feedback") {
        await showFeedback(sessionId);
        return;
      }
      showQuestion(
        result.next,
        questionNumber === null || result.turn_count !== turnCount + 1
          ? null
          : questionNumber + Number(result.next.type === "question"),
      );
    } catch (reason) {
      handleError(reason, "Your answer didn’t go through. Try again.");
    } finally {
      setPreview("");
      setBusy(false);
    }
  }

  function reset(next: Phase = "welcome") {
    setPhase(next);
    setSessionId("");
    setQuestion(null);
    setQuestionNumber(null);
    nextDraftRef.current = "";
    setNextDraft("");
    setPreview("");
    setAnswer("");
    setFeedback(null);
    setTurnCount(0);
    setError("");
  }

  /** Leave the interview without ending it: Start picks it up again, with any unsent draft. */
  function backToDashboard() {
    if (busy) return;
    if (phase === "interview" && answer.trim()) {
      interruptedAnswer.current = { sessionId, turn: turnCount, text: answer };
    }
    reset("dashboard");
  }

  const topbar = (
    <header className="topbar">
      <a
        className="brand"
        href="#home"
        onClick={(event) => {
          event.preventDefault();
          reset(userId ? "dashboard" : "welcome");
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
  );

  // The dashboard brings its own sidebar layout, so it sits under the top bar instead of in <main>.
  if (phase === "dashboard" && userId) {
    return (
      <div className="page-shell">
        {topbar}
        <Dashboard starting={busy} error={error} onStart={() => void begin()} />
      </div>
    );
  }

  const backButton = (
    <button
      className="link-button back-link"
      type="button"
      onClick={backToDashboard}
      disabled={busy}
    >
      ← Back to dashboard
    </button>
  );

  return (
    <div className="page-shell">
      {topbar}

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
          <div className="with-back with-back-wide">
            {backButton}
            <ResumeCheck starting={busy} onContinue={continueFromResume} />
            {error && <p role="alert">{error}</p>}
          </div>
        )}

        {phase === "interview" && question && (
          <section
            className="interview-layout"
            aria-labelledby="interview-title"
          >
            {backButton}
            <h1 id="interview-title" className="visually-hidden">
              Practice interview
            </h1>
            <QuestionStage
              mood={
                preview
                  ? "speaking"
                  : codyMood({
                      error: Boolean(error),
                      ending: false,
                      leaving: false,
                      busy,
                      asking,
                      firstQuestion: questionNumber === 1,
                      followUp: question.kind === "follow_up",
                      typing: Boolean(answer.trim()),
                    })
              }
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
              leaving={false}
            />
            <form
              className="answer-panel"
              onSubmit={(event) => {
                event.preventDefault();
                void sendAnswer();
              }}
            >
              <label htmlFor="answer">
                {draftingNext ? "Your next answer" : "Your answer"}
              </label>
              <textarea
                id="answer"
                ref={answerRef}
                disabled={busy && !draftingNext}
                value={draftingNext ? nextDraft : answer}
                onChange={(event) => {
                  if (draftingNext) {
                    nextDraftRef.current = event.target.value;
                    setNextDraft(event.target.value);
                  } else {
                    setAnswer(event.target.value);
                  }
                }}
                maxLength={MAX_ANSWER_LENGTH}
                placeholder="For a story question, say what happened, what you did, and how it turned out."
                rows={4}
                required
              />
              <div className="answer-footer">
                <span>
                  {(draftingNext ? nextDraft : answer).length >=
                    SHOW_COUNTER_FROM &&
                    `${(draftingNext ? nextDraft : answer).length.toLocaleString()} / ${MAX_ANSWER_LENGTH.toLocaleString()}`}
                </span>
                <button
                  className="button"
                  type="submit"
                  disabled={busy || !answer.trim()}
                >
                  {draftingNext
                    ? "Saving previous answer…"
                    : busy
                      ? "Sending…"
                      : "Send answer"}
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
                </div>
                {!feedback.grows?.length &&
                  !feedback.dimensions.length &&
                  !feedback.note && (
                    <section className="score-card">
                      <h2>Practice for your next interview</h2>
                      {feedback.practice_tips?.length ? (
                        <ul className="feedback-points">
                          {feedback.practice_tips.map((tip) => (
                            <li key={tip}>{tip}</li>
                          ))}
                        </ul>
                      ) : (
                        <p>
                          Try answering one question with a specific example:
                          describe your decision, explain your reason, and say
                          how it turned out.
                        </p>
                      )}
                    </section>
                  )}
                {feedback.can_retry && (
                  <div className="feedback-note">
                    <p>
                      {feedback.dimensions.length || feedback.grows.length
                        ? "Some answers still need feedback."
                        : "Your answers are saved. You can try generating your personal feedback again."}
                    </p>
                    <button
                      type="button"
                      className="button"
                      disabled={busy}
                      onClick={() => void retryFeedback()}
                    >
                      {busy ? "Getting feedback…" : "Generate missing feedback"}
                    </button>
                    {error && <p role="alert">{error}</p>}
                  </div>
                )}
                {(feedback.dimensions.length > 0 ||
                  feedback.grows?.length > 0) && (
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
                                    See question{" "}
                                    {feedback.questions[item.turn_index].number}
                                    {feedback.questions[item.turn_index]
                                      .kind === "follow_up"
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
                )}
                {feedback.dimensions.length > 0 && (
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
                        <p>
                          {item.evidence.find((e) => e.rationale)?.rationale ||
                            skillPractice[item.dimension]}
                        </p>
                        {item.evidence.length > 0 && (
                          <details>
                            <summary>See the question and your words</summary>
                            {item.evidence.map((evidence, index) => (
                              <blockquote key={index}>
                                <QuestionCaption
                                  question={
                                    feedback.questions?.[evidence.turn_index]
                                  }
                                />
                                “{evidence.quote}”
                              </blockquote>
                            ))}
                          </details>
                        )}
                      </article>
                    ))}
                  </section>
                )}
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
                <button
                  className="button"
                  onClick={() => {
                    sessionStorage.removeItem("pendingInterview");
                    reset(userId ? "dashboard" : "welcome");
                  }}
                >
                  Back to dashboard
                </button>
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

// Older reports retained the evidence but did not save the model's skill explanation.
const skillPractice: Record<string, string> = {
  communication:
    "Next time, lead with your main point, then illustrate it with one detail.",
  problem_solving:
    "Talk through an example and explain how you checked that your approach worked.",
  learning_ability:
    "Name one thing you learned and describe where you used it again.",
  ownership_and_initiative:
    "Identify a choice you personally made and what happened because of it.",
  collaboration:
    "Describe what a teammate contributed and how you worked together on a decision.",
  motivation_and_self_awareness:
    "Explain why the work mattered to you and what you would do differently now.",
  professionalism:
    "Give an example of how you handled a commitment or communicated a setback.",
};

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
