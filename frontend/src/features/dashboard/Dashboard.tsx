import { useState } from "react";
import { HomeView } from "./HomeView";
import { MyScores } from "./MyScores";
import { PastInterviews } from "./PastInterviews";
import { SettingsView } from "./SettingsView";

type View = "home" | "interviews" | "scores" | "settings";

const titles: Record<View, string> = {
  home: "Welcome back",
  interviews: "Past interviews",
  scores: "My scores",
  settings: "Settings",
};

type Props = {
  starting: boolean;
  error: string;
  onStart: () => void;
};

export function Dashboard({ starting, error, onStart }: Props) {
  const [view, setView] = useState<View>("home");

  function navButton(id: View, label: string) {
    return (
      <button
        type="button"
        aria-current={id === view ? "page" : undefined}
        onClick={() => setView(id)}
      >
        {label}
      </button>
    );
  }

  return (
    <div className="dash">
      <nav className="dash-nav" aria-label="Main">
        {navButton("home", "Home")}
        <button type="button" onClick={onStart} disabled={starting}>
          Start interview
        </button>
        {navButton("interviews", "Past interviews")}
        {navButton("scores", "My scores")}
        {navButton("settings", "Settings")}
      </nav>
      <main className="dash-main" aria-labelledby="dash-title">
        <div className="dash-heading">
          <h1 id="dash-title">{titles[view]}</h1>
          <button
            type="button"
            className="button"
            onClick={onStart}
            disabled={starting}
          >
            {starting ? "Starting…" : "Start today’s interview"}
          </button>
        </div>
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
        {view === "home" && <HomeView />}
        {view === "interviews" && <PastInterviews />}
        {view === "scores" && <MyScores />}
        {view === "settings" && <SettingsView />}
      </main>
    </div>
  );
}
