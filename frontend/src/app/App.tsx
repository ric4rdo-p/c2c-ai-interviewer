import { useEffect, useRef, useState, type CSSProperties } from "react";
import logo from "../assets/c2c-logo.svg";
import { LoginForm } from "../features/login/LoginForm";
import { ResumeCheck } from "../features/resume/ResumeCheck";
import {
  ApiError,
  getFeedback,
  getMe,
  logout,
  startInterview,
  submitAnswer,
} from "../lib/api";
import type { FeedbackResponse } from "../types/interview";

type Phase = "loading" | "welcome" | "resume" | "interview" | "feedback";
type Level = FeedbackResponse["feedback"]["dimensions"][number]["level"];
type ChatMessage = { speaker: "interviewer" | "student"; text: string };

const MAX_ANSWER_LENGTH = 5000;
// The counter only appears near the limit, where it helps.
const SHOW_COUNTER_FROM = MAX_ANSWER_LENGTH - 1000;
const LOGIN_ENDED = "Your login has ended. Please log in again.";

function App() {
  const [phase, setPhase] = useState<Phase>("loading");
  const [userId, setUserId] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [answer, setAnswer] = useState("");
  const [turnCount, setTurnCount] = useState(0);
  const [feedback, setFeedback] = useState<FeedbackResponse["feedback"] | null>(
    null,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // A page refresh keeps the login: the browser still holds the cookie.
  useEffect(() => {
    getMe()
      .then((me) => setUserId(me?.user_id ?? null))
      .catch(() => setUserId(null))
      .finally(() => setPhase("welcome"));
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth",
      block: "end",
    });
  }, [messages]);

  /** A 401 means the login ended (expired, logged out elsewhere, or its access code was
   * removed): go back to the login form. Anything else is shown where it happened. */
  function handleError(reason: unknown, fallback: string) {
    if (reason instanceof ApiError && reason.status === 401) {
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
      const result = await startInterview();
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
        setMessages(
          result.next?.text
            ? [{ speaker: "interviewer", text: result.next.text }]
            : [],
        );
        // A new interview starts with the resume check; a resumed one goes straight back in.
        setPhase(result.turn_count === 0 ? "resume" : "interview");
      }
    } catch (reason) {
      handleError(reason, "Couldn’t start the interview. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function showFeedback(id: string) {
    setPhase("feedback");
    setFeedback(null);
    const result = await getFeedback(id);
    setFeedback(result.feedback);
  }

  function loggedIn(id: string) {
    setUserId(id);
    void begin();
  }

  async function logOut() {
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
      const result = await submitAnswer(sessionId, text);
      setAnswer("");
      setTurnCount(result.turn_count);
      setMessages((current) => [
        ...current,
        { speaker: "student", text },
        ...(result.next.text && result.next.type !== "end"
          ? [{ speaker: "interviewer" as const, text: result.next.text }]
          : []),
      ]);
      if (result.next.type === "end" || result.state === "awaiting_feedback") {
        await showFeedback(sessionId);
      }
    } catch (reason) {
      handleError(reason, "Your answer didn’t go through. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setPhase("welcome");
    setSessionId("");
    setMessages([]);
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
          <ResumeCheck onContinue={() => setPhase("interview")} />
        )}

        {phase === "interview" && (
          <section
            className="interview-layout"
            aria-labelledby="interview-title"
          >
            <div className="interview-heading">
              <h1 id="interview-title">Practice interview</h1>
              <span className="progress">Question {turnCount + 1}</span>
            </div>
            <section className="chat-card" aria-label="Interview chat">
              <div className="chat-thread" aria-live="polite">
                {messages.map((message, index) => (
                  <article
                    className={`chat-message chat-${message.speaker} reveal`}
                    key={`${message.speaker}-${index}`}
                  >
                    <span className="chat-name">
                      {message.speaker === "interviewer"
                        ? "Interviewer"
                        : "You"}
                    </span>
                    <p>{message.text}</p>
                  </article>
                ))}
                {busy && (
                  <p className="chat-waiting" role="status">
                    Waiting for the interviewer…
                  </p>
                )}
                <div ref={messagesEndRef} />
              </div>
              <form
                className="chat-composer"
                onSubmit={(event) => {
                  event.preventDefault();
                  void sendAnswer();
                }}
              >
                <label htmlFor="answer">Your answer</label>
                <textarea
                  id="answer"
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
                    Each rubric area shows a level and the parts of your answers
                    it’s based on.
                  </p>
                </div>
                {feedback.note && (
                  <p className="feedback-note">{feedback.note}</p>
                )}
                <div className="score-list">
                  {feedback.dimensions.map((item, index) => (
                    <article
                      className="score-card reveal"
                      key={item.dimension}
                      style={{ "--i": index } as CSSProperties}
                    >
                      <div className="score-heading">
                        <h2>{dimensionLabel(item.dimension)}</h2>
                        <LevelMeter level={item.level} />
                      </div>
                      {item.evidence.map((evidence, index) => (
                        <blockquote key={`${evidence.turn_index}-${index}`}>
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
                </div>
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
