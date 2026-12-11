import { useRef, useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { Menu, X, Waves } from "lucide-react";
import { Button, Navigation } from "./ui.jsx";

const links = [["Platform", "/platform"], ["Solutions", "/solutions"], ["How it works", "/how-it-works"], ["Security", "/security"], ["Docs", "/docs"]];

export function Wordmark() {
  return <Link className="ml-wordmark" to="/" aria-label="Maritime Ledger home">
    <span className="ml-wordmark-icon"><Waves size={22} aria-hidden="true" /></span>Maritime Ledger
  </Link>;
}

export default function MarketingLayout() {
  const location = useLocation();
  const [openedAt, setOpenedAt] = useState(null);
  const open = openedAt === location.key;
  const toggle = useRef(null);
  function close() { setOpenedAt(null); }

  return <div className="ml-site">
    <a className="ml-skip" href="#main-content">Skip to content</a>
    <header className="ml-site-header" onKeyDown={event => {
      if (open && event.key === "Escape") { close(); toggle.current?.focus(); }
    }}>
      <div className="ml-container ml-site-nav">
        <Wordmark />
        <div className={open ? "ml-nav-panel ml-nav-panel--open" : "ml-nav-panel"} id="marketing-menu">
          <Navigation label="Main navigation" items={links} onNavigate={close} />
          <div className="ml-nav-actions"><Link to="/login" onClick={close}>Sign in</Link><Button to="/app" onClick={close}>Open workspace</Button></div>
        </div>
        <button className="ml-menu" type="button" ref={toggle} aria-expanded={open} aria-controls="marketing-menu"
          aria-label={open ? "Close navigation" : "Open navigation"} onClick={() => setOpenedAt(open ? null : location.key)}>
          {open ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
        </button>
      </div>
    </header>
    <main id="main-content" tabIndex={-1}><Outlet /></main>
    <footer className="ml-footer"><div className="ml-container ml-footer-grid">
      <div><Wordmark /><p>Reconciliation, evidence and human review for financial operations.</p></div>
      <Navigation label="Footer navigation" items={[...links, ["About", "/about"], ["Contact", "/contact"]]} />
      <p className="ml-footer-note">RazorRecon AI · Private evaluation · Synthetic demonstration data</p>
    </div></footer>
  </div>;
}
