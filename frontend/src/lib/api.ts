import type {
  AnswerResponse,
  FeedbackResponse,
  StartResponse,
} from "../types/interview";

const API_URL = import.meta.env.VITE_API_URL;

async function request<T>(
  path: string,
  accessCode: string,
  init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        "X-Access-Code": accessCode,
        ...init?.headers,
      },
    });
  } catch {
    throw new Error(
      "Can’t reach the interview server. Check that the backend is running, then try again.",
    );
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail =
      typeof body === "object" &&
      body !== null &&
      "detail" in body &&
      typeof body.detail === "string"
        ? body.detail
        : "Something went wrong. Please try again.";
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const startInterview = (accessCode: string) =>
  request<StartResponse>("/sessions", accessCode, { method: "POST" });

export const submitAnswer = (
  sessionId: string,
  accessCode: string,
  text: string,
) =>
  request<AnswerResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/answers`,
    accessCode,
    {
      method: "POST",
      body: JSON.stringify({ text }),
    },
  );

export const getFeedback = (sessionId: string, accessCode: string) =>
  request<FeedbackResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/feedback`,
    accessCode,
    { method: "POST" },
  );
