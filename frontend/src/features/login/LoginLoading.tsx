import { CODY } from "../interview/cody";

/** A short hello shown between logging in and the dashboard. */
export function LoginLoading() {
  return (
    <div className="login-loading" role="status">
      <img src={CODY.greeting.sprite} alt="" width={140} height={140} />
      <p>
        Getting your dashboard ready
        <span className="login-loading-dots" aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
      </p>
    </div>
  );
}
