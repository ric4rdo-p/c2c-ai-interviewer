import type { ReactNode } from "react";
import { useSmoothScroll } from "../../lib/useSmoothScroll";
import greeting from "../../assets/cody-01-greeting.svg";
import { HeroStage } from "./HeroStage";
import { StoryTrail } from "./StoryTrail";
import { StoryScene } from "./StoryScene";
import "./landing.css";

const evidence =
  "I checked each motor connection, found a loose wire, and fixed it.";
const moments = [
  {
    title: "Start with one real story.",
    detail:
      "A class project. A club. A problem you figured out. Pick something you remember.",
    speaker: "Cody asks",
    quote: "Tell me about a time you got stuck on a problem. What did you do?",
  },
  {
    title: "Your words. Not a script.",
    detail:
      "Talk it through like you’re explaining it to someone who wasn’t there.",
    speaker: "You answer",
    quote: `Our robot stopped moving before a demo. ${evidence} The robot worked for the demo.`,
  },
  {
    title: "Go a little deeper.",
    detail:
      "Cody picks up a thread in your answer. A follow-up is a chance to add something, not a trick question.",
    speaker: "Cody follows up",
    quote: "What did that experience teach you about solving problems?",
  },
  {
    title: "See what worked.",
    detail:
      "Your Glow shows a strength in your answer. Your Grow gives you one thing to try next time.",
    speaker: "Your feedback",
    quote: evidence,
  },
];

export function Landing({
  children,
  loggedIn,
}: {
  children: ReactNode;
  loggedIn: boolean;
}) {
  useSmoothScroll();
  return (
    <div className="story-landing">
      <HeroStage>
        <div className="landing-wrap landing-hero-grid">
          <div className="hero-copy">
            <h1>
              Hi, I’m Cody.
              <br />
              Let’s practice.
            </h1>
            <p>
              Your interview practice partner. Talk through internship questions
              and get feedback in your own words.
            </p>
            <div className="landing-links">
              <a className="button" href="#practice">
                {loggedIn ? "Start practicing" : "Log in to practice"}
              </a>
              <a href="#example">See how it works ↓</a>
            </div>
            <small>No timer. Never used for placement.</small>
          </div>
        </div>
        <figure className="cody-portrait">
          <img src={greeting} alt="Cody waves hello" />
          <figcaption>“One question at a time.”</figcaption>
        </figure>
      </HeroStage>
      <div className="example-wrap">
        <section id="example" className="landing-wrap example-story">
          <StoryTrail />
          <header>
            <h2>
              Try a question.
              <br />
              See what happens.
            </h2>
            <p>
              Follow one fictional practice interview, from the first question
              to the feedback.
            </p>
          </header>
          <div className="story-moments">
            {moments.map((moment, index) => (
              <article className="story-moment" key={moment.title}>
                <div className="moment-row">
                  <div className="moment-intro">
                    <small>{index + 1} of 4</small>
                    <h3>{moment.title}</h3>
                    <p>{moment.detail}</p>
                  </div>
                  <div className="moment-excerpt">
                    <strong>{moment.speaker}</strong>
                    {index === 3 && (
                      <p>
                        <b>Glow:</b> You made your actions clear.
                      </p>
                    )}
                    <blockquote>“{moment.quote}”</blockquote>
                    {index === 3 && (
                      <p>
                        <b>Grow:</b> Finish with what you would do differently
                        next time.
                      </p>
                    )}
                  </div>
                </div>
                {index < moments.length - 1 && <StoryScene chapter={index} />}
              </article>
            ))}
          </div>
        </section>
      </div>
      <section className="landing-promise">
        <div className="landing-wrap">
          <h2>
            Just practice.
            <br />
            Never placement.
          </h2>
          <p>
            This is a place to try, pause, and try again. Your practice scores
            never count toward internship placement.
          </p>
        </div>
      </section>
      <section className="landing-wrap landing-faq">
        <h2>Before you start.</h2>
        <div>
          <details open>
            <summary>Do I need a microphone?</summary>
            <p>
              You can use the current practice app by typing your answers. Voice
              practice is part of the full experience we’re building.
            </p>
          </details>
          <details>
            <summary>What gets saved?</summary>
            <p>
              Personal details are removed before answers are saved. No video is
              recorded, and audio is never saved.
            </p>
          </details>
          <details>
            <summary>What if I don’t know what to say?</summary>
            <p>
              Take your time. Start with something you figured out on your own,
              at school, or with a team.
            </p>
          </details>
        </div>
      </section>
      <section className="landing-close" id="practice">
        <div className="landing-wrap landing-close-grid">
          <div>
            <h2>
              Ready when
              <br />
              you are.
            </h2>
            <p>Bring a story. Cody will take it from there.</p>
            <img src={greeting} alt="" width="160" height="160" />
          </div>
          {children}
        </div>
      </section>
    </div>
  );
}
