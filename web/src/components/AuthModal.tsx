import { useState, type FormEvent } from "react";
import { X } from "lucide-react";

import { loginAccount, registerAccount } from "../api";
import type { AuthResponse } from "../types";

interface AuthModalProps {
  onClose: () => void;
  onSuccess: (auth: AuthResponse) => void;
}

export function AuthModal({ onClose, onSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const auth =
        mode === "login"
          ? await loginAccount(identifier, password)
          : await registerAccount(username, email, password);
      onSuccess(auth);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  function fillDemo() {
    setMode("login");
    setIdentifier("demo_candidate");
    setPassword("demo1234");
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Account authentication">
      <div className="modal-card">
        <div className="modal-header">
          <div>
            <h3>{mode === "login" ? "Sign in to My Code Judge" : "Create candidate account"}</h3>
            <p className="muted-text">Track solved problems, leaderboard rank, and submission history.</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close authentication modal">
            <X size={18} />
          </button>
        </div>

        <div className="tab-switch">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Existing Account
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            New Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          {mode === "login" ? (
            <label>
              <span>Username or Email</span>
              <input
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="demo_candidate or dev@example.com"
              />
            </label>
          ) : (
            <>
              <label>
                <span>Username</span>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="anup_dev"
                />
              </label>
              <label>
                <span>Email</span>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </label>
            </>
          )}

          <label>
            <span>Password</span>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
            />
          </label>

          {error && <div className="error-banner">{error}</div>}

          <div className="modal-actions">
            {mode === "login" && (
              <button type="button" className="btn-secondary" onClick={fillDemo}>
                Fill Demo Account
              </button>
            )}
            <button type="submit" data-testid="auth-submit-btn" className="btn-primary" disabled={busy}>
              {busy ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
