import { useState } from "react";

import { AlertCircle, CheckSquare } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

import PasswordField from "../components/PasswordField";

export default function Login() {
  const [params] = useSearchParams();
  const [submitting, setSubmitting] = useState(false);
  const errorCode = params.get("error");
  const error =
    errorCode === "TOO_MANY_REQUESTS"
      ? "Too many sign-in attempts. Try again in a minute."
      : errorCode === "UNAVAILABLE"
        ? "Sign-in is temporarily unavailable. Try again shortly."
        : errorCode
          ? "Invalid username or password."
          : null;

  return (
    <div className="auth-wrapper">
      <div className="card glass-card auth-card fade-in">
        <div style={{ textAlign: "center", marginBottom: "2rem" }}>
          <div className="brand" style={{ justifyContent: "center", marginBottom: "0.5rem" }}>
            <CheckSquare size={36} style={{ color: "var(--accent-color)" }} />
            <span style={{ fontSize: "2rem" }}>TodoSphere</span>
          </div>
          <h1 className="auth-heading">Sign in</h1>
        </div>

        {error && (
          <div className="form-error-alert" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form
          id="sign-in"
          method="post"
          action="/api/v1/auth/browser/login"
          autoComplete="on"
          onSubmit={() => setSubmitting(true)}
        >
          <div className="form-group">
            <label className="form-label" htmlFor="username">
              Username
            </label>
            <input
              id="username"
              name="username"
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              className="input-field"
              maxLength={50}
              required
            />
          </div>
          <PasswordField id="current-password" label="Password" autoComplete="current-password" />
          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%", marginTop: "1rem" }}
            disabled={submitting}
          >
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div style={{ textAlign: "center", marginTop: "1.5rem", fontSize: "0.875rem" }}>
          <span style={{ color: "var(--text-secondary)" }}>Don&apos;t have an account? </span>
          <Link to="/signup" style={{ fontWeight: 600 }}>
            Sign Up
          </Link>
        </div>
      </div>
    </div>
  );
}
