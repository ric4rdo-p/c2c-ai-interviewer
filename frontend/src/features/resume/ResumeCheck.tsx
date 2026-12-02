import { RedactedResume } from "./RedactedResume";
import { useResumeCheck } from "./useResumeCheck";

const LABEL_NAMES: Record<string, [string, string]> = {
  PERSON: ["name", "names"],
  EMAIL: ["email", "emails"],
  PHONE: ["phone number", "phone numbers"],
  SCHOOL: ["school", "schools"],
  LOCATION: ["place", "places"],
  ADDRESS: ["street address", "street addresses"],
  ZIP: ["ZIP code", "ZIP codes"],
  URL: ["link", "links"],
  URL_HANDLE: ["profile link", "profile links"],
  DATE_OF_BIRTH: ["birth date", "birth dates"],
  ID_NUMBER: ["ID number", "ID numbers"],
};

function describe(label: string, count: number) {
  const [one, many] = LABEL_NAMES[label] ?? [
    label.toLowerCase(),
    label.toLowerCase(),
  ];
  return `${count} ${count === 1 ? one : many}`;
}

import type { ResumeTopic } from "../../types/interview";

function resumeTopic(text: string): ResumeTopic | null {
  if (/\b(projects?|built|developed)\b/i.test(text)) return "project";
  if (/\b(volunteer(?:ed|ing)?|community service)\b/i.test(text))
    return "service";
  if (/\b(intern(?:ship)?|employment|work experience)\b/i.test(text))
    return "work";
  return null;
}

type Props = {
  onContinue: (topic: ResumeTopic | null, resumeText?: string) => void;
  starting: boolean;
};

export function ResumeCheck({ onContinue, starting }: Props) {
  const { file, previewUrl, result, busy, error, choose, check } =
    useResumeCheck();
  const removed = result
    ? Object.entries(result.removed).sort((a, b) => b[1] - a[1])
    : [];

  return (
    <section className="resume-layout" aria-labelledby="resume-title">
      <div className="resume-heading">
        <span className="progress">Step 1 of 2: your resume</span>
        <h1 id="resume-title">See what the AI sees</h1>
        <p>
          Upload your resume. Your name and contact details are removed on our
          server before any AI reads it. Nothing is saved.
        </p>
      </div>

      <form
        className="resume-upload"
        onSubmit={(event) => {
          event.preventDefault();
          void check();
        }}
      >
        <label className="drop-zone" htmlFor="resume-file">
          <strong>{file ? file.name : "Choose your resume"}</strong>
          <small>PDF, up to 2 MB</small>
        </label>
        <input
          id="resume-file"
          className="visually-hidden"
          type="file"
          accept="application/pdf"
          onChange={(event) => choose(event.target.files?.[0] ?? null)}
        />
        <button className="button" type="submit" disabled={!file || busy}>
          {busy ? "Checking…" : "Check my resume"}
        </button>
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
      </form>

      {result && (
        <>
          <p className="resume-summary" role="status">
            <strong>Removed before the AI sees it:</strong>{" "}
            {removed.length
              ? removed
                  .map(([label, count]) => describe(label, count))
                  .join(" · ")
              : "nothing personal found"}
          </p>
          <div className="resume-compare">
            <article className="resume-panel">
              <h2>Your resume</h2>
              <object
                className="resume-pdf"
                data={`${previewUrl}#toolbar=0&navpanes=0&view=FitH`}
                type="application/pdf"
                aria-label="Your uploaded resume"
              >
                <p>Your browser can’t preview this PDF.</p>
              </object>
            </article>
            <article className="resume-panel">
              <h2>What the AI sees</h2>
              <RedactedResume text={result.redacted_text} />
            </article>
          </div>
        </>
      )}

      <div className="resume-actions">
        {!result && (
          <button
            className="button button-secondary"
            type="button"
            onClick={() => onContinue(null)}
            disabled={starting || busy}
          >
            Skip for now
          </button>
        )}
        <button
          className="button"
          type="button"
          onClick={() =>
            onContinue(
              result ? resumeTopic(result.redacted_text) : null,
              result?.redacted_text.slice(0, 12000),
            )
          }
          disabled={!result || starting || busy}
        >
          Continue to your interview
        </button>
      </div>
    </section>
  );
}
