import { useEffect, useState } from "react";
import { redactResume } from "../../lib/api";
import type { ResumeRedactionResponse } from "../../types/interview";

const MAX_BYTES = 2_000_000;

/** Upload a PDF resume and get back only its redacted text. Everything stays in memory. */
export function useResumeCheck(accessCode: string) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [result, setResult] = useState<ResumeRedactionResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // The preview is a temporary in-memory link to the student's own file. Free it when done.
  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function choose(next: File | null) {
    setResult(null);
    setError("");
    if (next && next.type !== "application/pdf") {
      setError("Please choose a PDF file.");
      return;
    }
    if (next && next.size > MAX_BYTES) {
      setError("That file is over 2 MB. Try exporting a smaller PDF.");
      return;
    }
    setFile(next);
  }

  async function check() {
    if (!file || busy) return;
    setBusy(true);
    setError("");
    try {
      setResult(await redactResume(accessCode, file));
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Your resume couldn’t be checked. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return { file, previewUrl, result, busy, error, choose, check };
}
