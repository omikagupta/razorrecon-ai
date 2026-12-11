import { useEffect, useState } from "react";
import { organizationRequest } from "../services/api.js";
import { resetWorkspace } from "../services/organizationNavigation.js";
import { Button } from "./ui.jsx";

export default function OrganizationSwitcher({ account }) {
  const [items, setItems] = useState(null);
  const [cursor, setCursor] = useState(null);
  const [selection, setSelection] = useState(account.organization_id ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    organizationRequest().then(data => {
      if (active) { setItems(data.items ?? []); setCursor(data.next_cursor); }
    }, failure => { if (active) setError(failure.message); });
    return () => { active = false; };
  }, []);
  async function more() {
    setBusy(true);
    try {
      const data = await organizationRequest("?after=" + encodeURIComponent(cursor));
      setItems(current => [...current, ...data.items]);
      setCursor(data.next_cursor);
      setError("");
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  async function change(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await organizationRequest("/switch", "POST", { organization_id: selection });
      resetWorkspace();
    } catch (failure) { setError(failure.message); setBusy(false); }
  }
  return <form className="ml-organization-switcher" onSubmit={change}>
    <label htmlFor="active-organization">Organization</label>
    <select id="active-organization" value={selection} onChange={event => setSelection(event.target.value)} disabled={!items || busy}>
      {!account.organization_id && <option value="">Choose an organization</option>}
      {account.organization_id && !items?.some(item => item.id === account.organization_id) &&
        <option value={account.organization_id}>{account.organization_name ?? "Current organization"}</option>}
      {items?.map(item => <option key={item.id} value={item.id}>
        {item.id === account.organization_id ? account.organization_name ?? item.name : item.name} · {item.role}
      </option>)}
    </select>
    {items?.length === 0 && <small>No organizations are available to this account.</small>}
    {(items?.length > 1 || (items?.length && !account.organization_id) || (selection && selection !== account.organization_id)) ?
      <Button type="submit" variant="secondary" disabled={busy || !selection || selection === account.organization_id}>Switch organization</Button> : null}
    {cursor && <Button variant="secondary" onClick={more} disabled={busy}>More organizations</Button>}
    {error && <p role="alert">{error}</p>}
  </form>;
}
