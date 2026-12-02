import { useState } from "react";

type Choice = { name: string; label: string; options: string[] };

const choices: Choice[] = [
  { name: "answer-mode", label: "How I answer", options: ["Type", "Speak"] },
  {
    name: "voice-speed",
    label: "Interviewer speaking speed",
    options: ["Slower", "Normal", "Faster"],
  },
  { name: "text-size", label: "Text size", options: ["Normal", "Large"] },
];

const toggles = [
  { name: "read-aloud", label: "Read questions out loud" },
  { name: "cody-motion", label: "Show Cody’s animations" },
  { name: "tips", label: "Show a tip before each question" },
];

// These are a preview: they live in this page's memory and don't change the
// interview yet.
export function SettingsView() {
  const [picked, setPicked] = useState<Record<string, string>>({
    "answer-mode": "Type",
    "voice-speed": "Normal",
    "text-size": "Normal",
  });
  const [on, setOn] = useState<Record<string, boolean>>({
    "read-aloud": true,
    "cody-motion": true,
    tips: false,
  });

  return (
    <section
      className="dash-card dash-panel dash-settings"
      aria-labelledby="settings-title"
    >
      <h2 id="settings-title">Interview settings</h2>
      <p className="dash-muted">
        Preview only: these aren’t saved and don’t change the interview yet.
      </p>
      {choices.map((choice) => (
        <fieldset key={choice.name} className="dash-setting">
          <legend>{choice.label}</legend>
          <div className="dash-segmented">
            {choice.options.map((option) => (
              <label key={option}>
                <input
                  type="radio"
                  name={choice.name}
                  value={option}
                  checked={picked[choice.name] === option}
                  onChange={() =>
                    setPicked((all) => ({ ...all, [choice.name]: option }))
                  }
                />
                <span>{option}</span>
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      {toggles.map((toggle) => (
        <label key={toggle.name} className="dash-setting dash-toggle">
          <span>{toggle.label}</span>
          <input
            type="checkbox"
            role="switch"
            checked={on[toggle.name]}
            onChange={(event) =>
              setOn((all) => ({ ...all, [toggle.name]: event.target.checked }))
            }
          />
        </label>
      ))}
    </section>
  );
}
