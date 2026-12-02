import { useState } from "react";
import { login } from "../../lib/api";

/** The login form's fields. The access code and password stay in memory and are cleared
 * as soon as the login succeeds; after that the backend's HttpOnly cookie does the work. */
export function useLogin(onLoggedIn: (userId: string) => void) {
  const [accessCode, setAccessCode] = useState("");
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ready = Boolean(accessCode.trim() && userId.trim() && password);

  async function submit() {
    if (!ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await login(accessCode.trim(), userId.trim(), password);
      setAccessCode("");
      setPassword("");
      onLoggedIn(result.user_id);
    } catch (reason) {
      setPassword("");
      setError(
        reason instanceof Error
          ? reason.message
          : "Couldn’t log in. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return {
    accessCode,
    setAccessCode,
    userId,
    setUserId,
    password,
    setPassword,
    ready,
    busy,
    error,
    submit,
  };
}
