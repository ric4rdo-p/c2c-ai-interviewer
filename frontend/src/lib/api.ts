import type {
  AnswerResponse,
  FeedbackResponse,
  LoginResponse,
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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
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
export async function getMe(): Promise<LoginResponse | null> {
  try {
    return await request<LoginResponse>("/auth/me");
  } catch (reason) {
    if (reason instanceof ApiError && reason.status === 401) return null;
    throw reason;
  }
}

export const startInterview = () =>
  request<StartResponse>("/sessions", { method: "POST" });

export const submitAnswer = (sessionId: string, text: string) =>
  request<AnswerResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/answers`,
    {
      method: "POST",
      body: JSON.stringify({ text }),
    },
  );

export const getFeedback = (sessionId: string) =>
  request<FeedbackResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/feedback`,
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
