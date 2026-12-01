import { useEffect, useRef, useState } from "react";
import { getFeedback, startInterview, submitAnswer } from "../lib/api";
import type { FeedbackResponse } from "../types/interview";

type Phase = "welcome" | "interview" | "feedback";
type ChatMessage = { speaker: "interviewer" | "student"; text: string };

function App() {
  const [phase, setPhase] = useState<Phase>("welcome");
  const [accessCode, setAccessCode] = useState("");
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

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages]);

  async function begin() {
    if (!accessCode.trim()) return;
    setBusy(true);
    setError("");
    try {
      const result = await startInterview(accessCode.trim());
      setSessionId(result.session_id);
      setTurnCount(result.turn_count);
      if (result.state === "complete") {
        await showFeedback(result.session_id, accessCode.trim());
      } else if (
        result.state === "awaiting_feedback" ||
        result.state === "scoring"
      ) {
        await showFeedback(result.session_id, accessCode.trim());
      } else {
        setMessages(
          result.next?.text
            ? [{ speaker: "interviewer", text: result.next.text }]
            : [],
        );
        setPhase("interview");
      }
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Couldn’t start the interview. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function showFeedback(id: string, code: string) {
    setPhase("feedback");
    setFeedback(null);
    const result = await getFeedback(id, code);
    setFeedback(result.feedback);
  }

  async function retryFeedback() {
    if (!sessionId) return;
    setBusy(true);
    setError("");
    try {
      await showFeedback(sessionId, accessCode.trim());
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Feedback couldn’t load. Try again.",
      );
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
      const result = await submitAnswer(sessionId, accessCode.trim(), text);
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
        await showFeedback(sessionId, accessCode.trim());
      }
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Your answer didn’t go through. Try again.",
      );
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
          aria-label="Code2College Interview Practice home"
          onClick={(event) => {
            event.preventDefault();
            reset();
          }}
        >
          <span className="brand-mark" aria-hidden="true">
            C2C
          </span>
          <span className="brand-name">
            Code<span>2</span>College
          </span>
        </a>
        <span className="topbar-note">Your practice space</span>
      </header>

      <main>
        {phase === "welcome" && (
          <section className="welcome-layout" aria-labelledby="welcome-title">
            <div className="welcome-copy">
              <span className="eyebrow">
                <span className="sparkle" aria-hidden="true">
                  ✦
                </span>{" "}
                YOUR NEXT CHAPTER STARTS HERE
              </span>
              <h1 id="welcome-title">
                Big interview energy.
                <br />
                <span>Zero pressure.</span>
              </h1>
              <p className="intro">
                Practice the questions that help you show what you can do. Take
                your time, think it through, and learn as you go.
              </p>
              <div className="promise-list">
                <div>
                  <span className="promise-icon">01</span>
                  <span>
                    <strong>Real-world practice</strong>
                    <small>Behavioral and technical questions</small>
                  </span>
                </div>
                <div>
                  <span className="promise-icon">02</span>
                  <span>
                    <strong>Your pace, your space</strong>
                    <small>Type it out. No timer, no pressure.</small>
                  </span>
                </div>
                <div>
                  <span className="promise-icon">03</span>
                  <span>
                    <strong>Feedback that helps</strong>
                    <small>Get useful tips at the end</small>
                  </span>
                </div>
              </div>
            </div>
            <form
              className="start-card"
              onSubmit={(event) => {
                event.preventDefault();
                void begin();
              }}
            >
              <div className="card-topline">
                <span className="status-dot" /> READY WHEN YOU ARE
              </div>
              <h2>Let’s get you started</h2>
              <p>Enter your practice code to jump into your interview.</p>
              <label htmlFor="access-code">Practice code</label>
              <input
                id="access-code"
                type="password"
                autoComplete="off"
                value={accessCode}
                onChange={(event) => setAccessCode(event.target.value)}
                placeholder="Enter your code"
                required
              />
              <button
                className="button button-primary button-wide"
                type="submit"
                disabled={busy || !accessCode.trim()}
              >
                {busy ? "Getting things ready…" : "Start practicing"}
                <span aria-hidden="true">→</span>
              </button>
              <p className="privacy-note">
                <span aria-hidden="true">✦</span> Your answers are private to
                your practice session.
              </p>
              {error && (
                <p className="error-message" role="alert">
                  {error}
                </p>
              )}
            </form>
            <div className="orbit orbit-one" aria-hidden="true" />
            <div className="orbit orbit-two" aria-hidden="true" />
          </section>
        )}

        {phase === "interview" && (
          <section
            className="interview-layout"
            aria-labelledby="interview-title"
          >
            <div className="interview-heading">
              <div>
                <span className="eyebrow">PRACTICE IN PROGRESS</span>
                <h1 id="interview-title">You’ve got this.</h1>
                <p>
                  Take a breath and answer in your own words. There’s no perfect
                  answer.
                </p>
              </div>
              <div className="progress-pill">
                <span className="progress-dot" /> Question {turnCount + 1}
              </div>
            </div>
            <section className="chat-card" aria-label="Interview chat">
              <div className="chat-thread" aria-live="polite">
                {messages.map((message, index) => (
                  <article
                    className={`chat-message chat-${message.speaker}`}
                    key={`${message.speaker}-${index}`}
                  >
                    <span className="chat-avatar" aria-hidden="true">
                      {message.speaker === "interviewer" ? "✳" : "Y"}
                    </span>
                    <div className="chat-content">
                      <span className="chat-name">
                        {message.speaker === "interviewer"
                          ? "Your interviewer"
                          : "You"}
                      </span>
                      <p>{message.text}</p>
                    </div>
                  </article>
                ))}
                {busy && (
                  <div className="chat-typing" role="status">
                    <span className="chat-avatar" aria-hidden="true">
                      ✳
                    </span>
                    Your interviewer is thinking…
                  </div>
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
                <label htmlFor="answer">Type your answer</label>
                <textarea
                  id="answer"
                  value={answer}
                  onChange={(event) => setAnswer(event.target.value)}
                  maxLength={5000}
                  placeholder="Write your answer here…"
                  rows={3}
                  required
                />
                <div className="answer-footer">
                  <span>{answer.length.toLocaleString()} / 5,000</span>
                  <button
                    className="button button-primary"
                    type="submit"
                    disabled={busy || !answer.trim()}
                  >
                    {busy ? "Sending…" : "Send answer"}
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
                {error && (
                  <p className="error-message" role="alert">
                    {error}
                  </p>
                )}
              </form>
            </section>
            <p className="gentle-reminder">
              <span aria-hidden="true">☀</span> It’s practice, not a test.
              You’re here to grow.
            </p>
          </section>
        )}

        {phase === "feedback" && (
          <section className="feedback-layout" aria-labelledby="feedback-title">
            {!feedback ? (
              <div className="feedback-hero">
                <span className="eyebrow">INTERVIEW COMPLETE</span>
                <h1 id="feedback-title">Putting your feedback together…</h1>
                <p>Hang tight—we’re getting your takeaways ready.</p>
                {error && (
                  <p className="error-message" role="alert">
                    {error}
                  </p>
                )}
                <button
                  className="button button-primary"
                  onClick={() => void retryFeedback()}
                  disabled={busy}
                >
                  {busy ? "Loading feedback…" : "Try loading feedback again"}
                </button>
              </div>
            ) : (
              <>
                <div className="feedback-hero">
                  <span className="eyebrow">YOU SHOWED UP. THAT COUNTS.</span>
                  <h1 id="feedback-title">
                    Look at you, leveling up.<span aria-hidden="true"> ✨</span>
                  </h1>
                  <p>
                    You finished your practice interview. Here are a few
                    takeaways to help with the next one.
                  </p>
                </div>
                {feedback.note && (
                  <div className="feedback-note">
                    <span aria-hidden="true">💡</span>
                    <p>{feedback.note}</p>
                  </div>
                )}
                <div className="score-grid">
                  {feedback.dimensions.map((item) => (
                    <article className="score-card" key={item.dimension}>
                      <div className="score-heading">
                        <h2>{item.dimension}</h2>
                        <span className={`level level-${item.level}`}>
                          {item.level}
                        </span>
                      </div>
                      {item.evidence.map((evidence, index) => (
                        <blockquote key={`${evidence.turn_index}-${index}`}>
                          “{evidence.quote}”
                        </blockquote>
                      ))}
                    </article>
                  ))}
                  {feedback.dimensions.length === 0 && (
                    <article className="score-card">
                      <h2>Your next step</h2>
                      <p>
                        Keep practicing out loud or on paper. Each try makes the
                        real thing feel more familiar.
                      </p>
                    </article>
                  )}
                </div>
                <div className="next-step">
                  <span className="next-step-icon" aria-hidden="true">
                    ✦
                  </span>
                  <div>
                    <strong>Every interview is a chance to grow.</strong>
                    <p>
                      Keep the momentum going—you’re building a skill that gets
                      stronger with practice.
                    </p>
                  </div>
                </div>
                <button className="button button-primary" onClick={reset}>
                  Back to start <span aria-hidden="true">→</span>
                </button>
              </>
            )}
          </section>
        )}
      </main>
      <footer>
        <span>Code2College</span>
        <span>Practice makes progress.</span>
      </footer>
    </div>
  );
}

export default App;
