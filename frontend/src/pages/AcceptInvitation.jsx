import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Wordmark } from "../components/MarketingLayout.jsx";
import { Button, Input } from "../components/ui.jsx";
import { accountRequest, organizationRequest } from "../services/api.js";
import { resetWorkspace } from "../services/organizationNavigation.js";
import "./account.css";

export default function AcceptInvitation() {
  const location = useLocation();
  const navigate = useNavigate();
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token"));
  const [account, setAccount] = useState(undefined);
  const [accepted, setAccepted] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (location.hash) navigate(location.pathname, { replace: true });
  }, [location.hash, location.pathname, navigate]);
  useEffect(() => {
    let active = true;
    accountRequest("session").then(data => { if (active) setAccount(data); },
      failure => { if (active) { setAccount(null); if (failure.status !== 401) setError(failure.message); } });
    return () => { active = false; };
  }, []);
  async function act(callback) {
    setBusy(true);
    setError("");
    try { await callback(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <main className="account-page"><section className="account-panel">
    <Wordmark /><h1>Accept workspace invitation</h1>
    {error && <p role="alert">{error}</p>}
    {!token ? <p>Open the original invitation email to continue.</p> : account === undefined ? <p role="status">Checking session…</p>
      : !account ? <>
        <p>Sign in using the verified email address that received the invitation.</p>
        <form onSubmit={event => {
          event.preventDefault();
          const credentials = Object.fromEntries(new FormData(event.currentTarget));
          act(async () => { await accountRequest("login", credentials); setAccount(await accountRequest("session")); });
        }}>
          <Input label="Email address" name="email" type="email" autoComplete="email" required />
          <Input label="Password" name="password" type="password" maxLength={128} autoComplete="current-password" required />
          <Button type="submit" disabled={busy}>Sign in</Button>
        </form>
        <p><Link to="/register">Create an account</Link> if needed, verify your email, then reopen the original invitation.</p>
      </> : <>
        <p>Signed in as <strong>{account.email}</strong>.</p>
        {accepted ? <>
          <p role="status">Invitation accepted. Your membership is active.</p>
          <Button disabled={busy} onClick={() => act(async () => {
            await organizationRequest("/switch", "POST", { organization_id: accepted });
            resetWorkspace();
          })}>Open invited organization</Button>
        </> : <>
          <Button disabled={busy} onClick={() => act(async () => {
            const result = await organizationRequest("/invitations/accept", "POST", { token });
            setAccepted(result.organization_id);
          })}>Accept invitation</Button>
          <Button variant="secondary" disabled={busy} onClick={() => act(async () => {
            await accountRequest("logout"); setAccount(null);
          })}>Use another account</Button>
        </>}
      </>}
  </section></main>;
}
