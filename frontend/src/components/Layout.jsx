import { useEffect, useState, useRef } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { Menu } from "lucide-react";
import { accountRequest, getDashboardAnalytics } from "../services/api.js";
import { Alert, Badge, Button, EmptyState, Loading } from "./ui.jsx";
import Sidebar from "./Sidebar.jsx";

const operations = new Set(["owner", "admin", "analyst"]);

async function loadSession() {
  try {
    return await accountRequest("session");
  } catch (error) {
    if (error.status !== 401) throw error;
    // The server permits this only when the operator opted into the local demo.
    await getDashboardAnalytics();
    return { role: "analyst", demo: true };
  }
}

export default function Layout() {
  const location = useLocation();
  const [openedAt, setOpenedAt] = useState(null);
  const [session, setSession] = useState({ loading: true });
  const [attempt, setAttempt] = useState(0);
  const menu = useRef(null);
  const open = openedAt === location.key;

  useEffect(() => {
    let active = true;
    loadSession().then(
      account => { if (active) setSession({ account }); },
      error => { if (active) setSession({ error }); },
    );
    return () => { active = false; };
  }, [attempt]);

  const signedIn = Boolean(session.account);
  useEffect(() => {
    if (!signedIn) return;
    const expire = () => setSession({ error: { status: 401 }, expired: true });
    window.addEventListener("maritime:unauthorized", expire);
    return () => window.removeEventListener("maritime:unauthorized", expire);
  }, [signedIn]);

  if (session.loading) return <main className="ml-workspace-fallback"><Loading /></main>;
  if (session.error) {
    const status = session.error.status;
    const signIn = { pathname: "/login" };
    return <main className="ml-workspace-fallback">
      {status === 401 ? <EmptyState title={session.expired ? "Your session has expired" : "Sign in to open your workspace"}>
        <p>Use a verified account to access the organization’s financial records.</p>
        <Button to={signIn} state={{ returnTo: location.pathname + location.search + location.hash }}>Sign in</Button>
      </EmptyState> : <Alert title={status === 403 ? "Workspace access denied" : "Workspace unavailable"}>
        <p>{status === 403 ? "Your account does not have access to this workspace." : "Check the connection and try again."}</p>
        <Button variant="secondary" onClick={() => { setSession({ loading: true }); setAttempt(attempt + 1); }}>Retry</Button>
      </Alert>}
      <p><Link to="/">Maritime Ledger home</Link></p>
    </main>;
  }

  const { account } = session;
  const [, , section, detail] = location.pathname.split("/");
  const sectionLabel = { exceptions: "Exceptions", runs: "Reconciliation runs", transactions: "Transactions",
    imports: "Imports", reports: "Reports", audit: "Audit" }[section];
  function close() { setOpenedAt(null); }
  return <div className="app-layout" onKeyDown={event => {
    if (open && event.key === "Escape") { close(); menu.current?.focus(); }
  }}>
    <a href="#workspace-content" className="ml-skip">Skip to content</a>
    <Sidebar isOpen={open} onClose={close} demo={account.demo} role={account.role} />
    {open && <button aria-label="Close workspace navigation" className="sidebar-backdrop" onClick={close} />}
    <main className="main-content">
      <header className="topbar">
        <div className="topbar-left">
          <button type="button" ref={menu} className="menu-toggle" aria-label="Toggle workspace navigation"
            aria-expanded={open} aria-controls="workspace-navigation" onClick={() => setOpenedAt(open ? null : location.key)}><Menu size={20} aria-hidden="true" /></button>
          <nav className="ml-breadcrumbs" aria-label="Breadcrumb">
            {section ? <Link to="/app">Workspace</Link> : <span aria-current="page">Workspace</span>}
            {section && <> / {detail ? <Link to={"/app/" + section}>{sectionLabel}</Link> : <span aria-current="page">{sectionLabel}</span>}</>}
            {detail && <span aria-current="page"> / Details</span>}
          </nav>
        </div>
        <div className="topbar-right"><Badge tone="sea">{account.demo ? "Synthetic demo" : account.role}</Badge>
          {!account.demo && <Link to="/account" aria-label="Account settings">Account</Link>}</div>
      </header>
      <section className="page-content" id="workspace-content" tabIndex={-1}>
        <Outlet context={{ canOperate: operations.has(account.role), demo: Boolean(account.demo), role: account.role }} />
      </section>
    </main>
  </div>;
}
