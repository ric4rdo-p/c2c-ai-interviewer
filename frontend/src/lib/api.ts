import type {
  AnswerResponse,
  FeedbackResponse,
  LoginResponse,
  NextItem,
  ResumeTopic,
  ResumeRedactionResponse,
  StartResponse,
} from "../types/interview";

const API_URL = import.meta.env.VITE_API_URL;

/** An error response from the backend. `status` 401 means the login is missing or ended. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function fetchApi(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      // Sends the HttpOnly login cookie the backend set. The page never reads it.
      credentials: "include",
      headers: {
        // A file upload sets its own multipart Content-Type.
        ...(init?.body instanceof FormData
          ? {}
          : { "Content-Type": "application/json" }),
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
    throw new ApiError(
      detail.charAt(0).toUpperCase() + detail.slice(1),
      response.status,
    );
  }
  return response;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetchApi(path, init);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const login = (accessCode: string, userId: string, password: string) =>
  request<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({
      access_code: accessCode,
      user_id: userId,
      password,
    }),
  });

export const logout = () => request<void>("/auth/logout", { method: "POST" });

/** The logged-in user, or null when there is no login (or it has ended). */
export const getMe = () => request<LoginResponse | null>("/auth/status");

export const setResumeOpener = (
  sessionId: string,
  topic: ResumeTopic | null,
  resumeText?: string,
) =>
  request<NextItem>(`/sessions/${encodeURIComponent(sessionId)}/opener`, {
    method: "POST",
    body: JSON.stringify({ topic, resume_text: resumeText }),
  });

export const startInterview = () =>
  request<StartResponse>("/sessions", { method: "POST" });

export const getSession = (id: string) =>
  request<{
    session_id: string;
    state: AnswerResponse["state"];
    turn_count: number;
    current: NextItem | null;
  }>("/sessions/" + encodeURIComponent(id));

export async function submitAnswer(
  sessionId: string,
  text: string,
  turn: number,
  preview: (text: string) => void,
): Promise<AnswerResponse> {
  const response = await fetchApi(
    "/sessions/" + encodeURIComponent(sessionId) + "/answers/stream",
    {
      method: "POST",
      body: JSON.stringify({ text, expected_turn: turn }),
    },
  );
  const reader = response.body
    ?.pipeThrough(new TextDecoderStream())
    .getReader();
  if (!reader)
    throw new Error("The response stream was interrupted. Try again.");
  let pending = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done)
        throw new Error(
          "The connection ended before the next turn arrived. Try again.",
        );
      pending += value;
      let newline: number;
      while ((newline = pending.indexOf("\n")) !== -1) {
        const event = JSON.parse(pending.slice(0, newline));
        pending = pending.slice(newline + 1);
        if (event.type === "error")
          throw new ApiError(event.detail, event.status);
        if (event.type === "preview") preview(event.text);
        if (event.type === "result") return event.answer;
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export const getFeedback = (sessionId: string, retryMissing = false) =>
  request<FeedbackResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/feedback${retryMissing ? "?retry_missing=true" : ""}`,
    { method: "POST" },
  );

export function redactResume(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<ResumeRedactionResponse>("/resumes/redact", {
    method: "POST",
    body,
  });
}
