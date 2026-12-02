import { layoutResume } from "./resumeLayout";

/** Text with each <LABEL> shown as a highlighted chip. Plain text only. */
function Redacted({ text }: { text: string }) {
  return (
    <>
      {text.split(/(<[A-Z_]+>)/).map((part, index) =>
        /^<[A-Z_]+>$/.test(part) ? (
          <mark className="redaction-token" key={index}>
            {part}
          </mark>
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </>
  );
}

/** The redacted text laid out like a one-page resume. */
export function RedactedResume({ text }: { text: string }) {
  return (
    <div className="resume-page">
      {layoutResume(text).map((line, index) => {
        switch (line.kind) {
          case "name":
            return (
              <p className="rp-name" key={index}>
                <Redacted text={line.text} />
              </p>
            );
          case "contact":
            return (
              <p className="rp-contact" key={index}>
                <Redacted text={line.text} />
              </p>
            );
          case "heading":
            return (
              <p className="rp-heading" key={index}>
                {line.text}
              </p>
            );
          case "entry":
            return (
              <div className="rp-entry" key={index}>
                <span>
                  <Redacted text={line.left} />
                </span>
                <span className="rp-date">
                  <Redacted text={line.right} />
                </span>
              </div>
            );
          case "bullet":
            return (
              <p className="rp-bullet" key={index}>
                <Redacted text={line.text} />
              </p>
            );
          default:
            return (
              <p className="rp-text" key={index}>
                <Redacted text={line.text} />
              </p>
            );
        }
      })}
    </div>
  );
}
