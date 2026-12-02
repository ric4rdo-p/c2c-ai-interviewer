/**
 * Turns the redacted resume text back into resume-shaped lines, so "What the AI sees" lines up
 * with the PDF beside it. The server sends one line per visual line, with wide gaps as " | ".
 */
export type ResumeLine =
  | { kind: "name"; text: string }
  | { kind: "contact"; text: string }
  | { kind: "heading"; text: string }
  | { kind: "entry"; left: string; right: string }
  | { kind: "bullet"; text: string }
  | { kind: "text"; text: string };

// A right-hand column holding a date: "Jun 2026 - Aug 2026", "2025 - Present", "Summer 2025".
const DATE_COLUMN =
  /^(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Spring|Summer|Fall|Winter|Expected|Class of)\b.*|\d{4}(?:\s*-\s*(?:\d{4}|Present))?)$/;
// A section heading: short, all capitals, no digits ("EXPERIENCE", "PARENT/GUARDIAN").
const HEADING = /^[A-Z][A-Z &/]{2,40}$/;

export function layoutResume(text: string): ResumeLine[] {
  const raw = text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  return raw.map((line, index): ResumeLine => {
    if (index === 0)
      return line.includes(" | ")
        ? { kind: "contact", text: line }
        : { kind: "name", text: line };
    if (index === 1 && !raw[0].includes(" | ") && !HEADING.test(line))
      return { kind: "contact", text: line };
    if (HEADING.test(line)) return { kind: "heading", text: line };
    if (line.startsWith("•"))
      return { kind: "bullet", text: line.replace(/^•\s*/, "") };
    const cut = line.lastIndexOf(" | ");
    if (cut > 0 && DATE_COLUMN.test(line.slice(cut + 3)))
      return {
        kind: "entry",
        left: line.slice(0, cut),
        right: line.slice(cut + 3),
      };
    return { kind: "text", text: line };
  });
}
