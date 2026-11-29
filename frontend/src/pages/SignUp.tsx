import { useState } from "react";

import { AlertCircle, CheckSquare } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

import PasswordField from "../components/PasswordField";

function signupError(code: string | null): string | null {
  switch (code) {
    case "CONFLICT":
      return "That username is already taken.";
    case "TOO_MANY_REQUESTS":
      return "Too many sign-up attempts. Try again in a minute.";
    case "INVALID_SIGNUP":
      return "Check your username and make sure both passwords match.";
    case null:
      return null;
    default:
      return "Sign-up is temporarily unavailable. Try again shortly.";
  }
}

export default function SignUp() {
  const [params] = useSearchParams();
  const [submitting, setSubmitting] = useState(false);
  const error = signupError(params.get("error"));

  return (
    <div className="auth-wrapper">
      <div className="card glass-card auth-card fade-in">
        <div style={{ textAlign: "center", marginBottom: "2rem" }}>
          <div className="brand" style={{ justifyContent: "center", marginBottom: "0.5rem" }}>
            <CheckSquare size={36} style={{ color: "var(--accent-color)" }} />
            <span style={{ fontSize: "2rem" }}>TodoSphere</span>
          </div>
          <h1 className="auth-heading">Create account</h1>
        </div>

        {error && (
          <div className="form-error-alert" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form
          id="sign-up"
          method="post"
          action="/api/v1/auth/browser/signup"
          autoComplete="on"
          onSubmit={() => setSubmitting(true)}
        >
          <div className="form-group">
            <label className="form-label" htmlFor="signup-username">
              Username
            </label>
            <input
              id="signup-username"
              name="username"
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              className="input-field"
              minLength={3}
              maxLength={50}
              pattern="[A-Za-z0-9_]{3,50}"
              title="Use 3 to 50 letters, numbers or underscores."
              required
            />
          </div>

          <PasswordField id="new-password" label="Password" autoComplete="new-password" />
          <PasswordField
            id="confirm-password"
            name="confirm_password"
            label="Confirm password"
            autoComplete="new-password"
          />

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%", marginTop: "1rem" }}
            disabled={submitting}
          >
            {submitting ? "Creating account…" : "Create account"}
          </button>
        </form>

        <div style={{ textAlign: "center", marginTop: "1.5rem", fontSize: "0.875rem" }}>
          <span style={{ color: "var(--text-secondary)" }}>Already have an account? </span>
          <Link to="/login" style={{ fontWeight: 600 }}>
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}
