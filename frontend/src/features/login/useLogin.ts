import { useState } from "react";
import { login } from "../../lib/api";

/** The login form's fields. The password stays in memory and is cleared
 * as soon as the login succeeds; after that the backend's HttpOnly cookie does the work. */
export function useLogin(onLoggedIn: (userId: string) => void) {
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ready = Boolean(userId.trim() && password);

  async function submit() {
    if (!ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await login(userId.trim(), password);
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
