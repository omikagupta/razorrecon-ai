import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { accountRequest } from "../services/api.js";
import { Wordmark } from "../components/MarketingLayout.jsx";
import { Button, Input } from "../components/ui.jsx";
import "./account.css";

const forms = {
  login: { title: "Sign in", email: true, password: "current-password" },
  register: { title: "Create account", email: true },
  "forgot-password": { title: "Request a password reset", email: true },
  "verify-email": { title: "Verify email and set password", password: "new-password", token: true },
  "reset-password": { title: "Set a new password", password: "new-password", token: true },
};

function SessionPanel() {
  const navigate = useNavigate();
  const [account, setAccount] = useState(null);
  const [error, setError] = useState(null);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    let active = true;
    accountRequest("session").then(
      (data) => { if (active) setAccount(data); },
      (failure) => { if (active) setError(failure); },
    );
    return () => { active = false; };
  }, []);

  async function signOut() {
    setSigningOut(true);
    setError(null);
    try {
      await accountRequest("logout");
      navigate("/login", { replace: true });
    } catch (failure) {
      setError(failure);
      setSigningOut(false);
    }
  }

  if (error?.status === 401) {
    return <><p>Your session has ended or you are signed out.</p><Link to="/login">Sign in</Link></>;
  }
  if (!account) return <p role="status">{error?.message ?? "Checking session…"}</p>;

  return (
    <>
      <p>Signed in as <strong>{account.email}</strong>.</p>
      <p>Workspace role <strong>{account.role}</strong>.</p>
      <p><Link to="/app">Open financial workspace</Link></p>
      {error && <p role="alert">{error.message}</p>}
      <button type="button" onClick={signOut} disabled={signingOut}>Sign out</button>
    </>
  );
}

export default function Account({ action }) {
  const location = useLocation();
  const navigate = useNavigate();
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token"));
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const form = forms[action];

  useEffect(() => {
    if (form?.token && location.hash) navigate(location.pathname, { replace: true });
  }, [form, location.hash, location.pathname, navigate]);

  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await accountRequest(action, form.token ? { ...fields, token } : fields);
      if (action === "login") {
        const requested = location.state?.returnTo;
        const target = typeof requested === "string" && /^\/app(?:[/?#]|$)/.test(requested) ? requested : "/app";
        navigate(target, { replace: true });
      }
      else if (form.token) navigate("/login", { replace: true });
      else setMessage(result.message);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="account-page">
      <section className="account-panel">
        <Wordmark />
        <h1>{form?.title ?? "Your account"}</h1>
        {!form && <SessionPanel />}
        {form?.token && !token && <p role="alert">Open the link from your account email to continue.</p>}
        {form && (!form.token || token) && (
          <form onSubmit={submit}>
            {form.email && <Input label="Email address" type="email" name="email" autoComplete="email" maxLength={254} required />}
            {form.password && (
              <Input label="Password" type="password" name="password" autoComplete={form.password}
                maxLength={128} minLength={form.token ? 15 : undefined}
                hint={form.token ? "Use at least 15 characters." : undefined} required />
            )}
            <Button type="submit" disabled={busy}>{busy ? "Working…" : form.title}</Button>
          </form>
        )}
        {error && <p role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}
        <nav aria-label="Account">
          {action !== "login" && <Link to="/login">Sign in</Link>}
          {action !== "register" && <Link to="/register">Create account</Link>}
          {action !== "forgot-password" && <Link to="/forgot-password">Forgot password</Link>}
        </nav>
      </section>
    </main>
  );
}
