import { useLogin } from "./useLogin";

type Props = {
  onLoggedIn: (userId: string) => void;
  /** Shown above the fields, e.g. when a login has ended. */
  notice?: string;
};

export function LoginForm({ onLoggedIn, notice }: Props) {
  const form = useLogin(onLoggedIn);
  const error = form.error || notice;

  return (
    <form
      className="start-card"
      aria-labelledby="login-title"
      onSubmit={(event) => {
        event.preventDefault();
        void form.submit();
      }}
    >
      <h2 id="login-title">Log in</h2>
      <p id="login-hint" className="field-hint">
        Code2College gives you your access code, user ID and password.
      </p>
      <label htmlFor="access-code">Access code</label>
      <input
        id="access-code"
        aria-describedby="login-hint"
        type="password"
        autoComplete="off"
        value={form.accessCode}
        onChange={(event) => form.setAccessCode(event.target.value)}
        required
      />
      <label htmlFor="user-id">User ID</label>
      <input
        id="user-id"
        type="text"
        autoComplete="username"
        autoCapitalize="none"
        spellCheck={false}
        placeholder="c2c-0001"
        value={form.userId}
        onChange={(event) => form.setUserId(event.target.value)}
        required
      />
      <label htmlFor="password">Password</label>
      <input
        id="password"
        type="password"
        autoComplete="current-password"
        value={form.password}
        onChange={(event) => form.setPassword(event.target.value)}
        required
      />
      <button
        className="button button-wide"
        type="submit"
        disabled={form.busy || !form.ready}
      >
        {form.busy ? "Logging in…" : "Log in"}
      </button>
      <p className="privacy-note">
        Names, emails and other personal details are removed from your answers
        before they’re saved.
      </p>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
