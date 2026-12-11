import { useState } from "react";
import { Alert, Button, Card, Input } from "../components/ui.jsx";
import { organizationRequest } from "../services/api.js";
import { workspaceChangeKey } from "../services/organizationNavigation.js";
import { readable, useRemote } from "../services/workspaceQuery.js";
import { RemoteState } from "./FinancialWorkspace.jsx";

const getSettings = () => organizationRequest("/settings");

export default function OrganizationSettings() {
  const [result, retry] = useRemote(getSettings, "");
  const [notice, setNotice] = useState(null);
  const [pending, setPending] = useState(false);
  async function rename(event) {
    event.preventDefault();
    const name = new FormData(event.currentTarget).get("name");
    setPending(true);
    setNotice(null);
    try {
      await organizationRequest("/settings", "PATCH", { name });
      setNotice({ success: "Organization name saved." });
      retry();
      window.dispatchEvent(new Event("maritime:organization-renamed"));
      try { localStorage.setItem(workspaceChangeKey + ":rename", crypto.randomUUID()); } catch { /* Storage is optional. */ }
    } catch (error) { setNotice({ error: error.message }); }
    finally { setPending(false); }
  }
  return <div className="ml-record-page">
    <header className="page-header"><div><h1>Organization settings</h1><p>Review the active workspace and its configuration.</p></div></header>
    {notice?.success && <p role="status" className="ml-record-notice">{notice.success}</p>}
    {notice?.error && <Alert title="Settings could not be saved"><p>{notice.error}</p></Alert>}
    <RemoteState result={result} retry={retry}>{workspace => <>
      <Card><h2>Workspace identity</h2>
        <dl className="ml-record-fields">
          <div><dt>Name</dt><dd>{workspace.name}</dd></div>
          <div><dt>Organization ID</dt><dd><code>{workspace.id}</code></dd></div>
          <div><dt>Your membership</dt><dd>Active · {readable(workspace.role)}</dd></div>
        </dl>
        {workspace.can_rename ? <form className="ml-record-filters" onSubmit={rename}>
          <Input label="Organization name" name="name" minLength={2} maxLength={100} defaultValue={workspace.name} required />
          <Button type="submit" disabled={pending}>Save name</Button>
        </form> : <p>Only an owner can rename the organization.</p>}
      </Card>
      <Card><h2>Workspace limits</h2>
        <dl className="ml-record-fields">
          <div><dt>CSV import</dt><dd>500 records or 128 KiB per file</dd></div>
          <div><dt>CSV export</dt><dd>1,000 rows or 256 KiB per export</dd></div>
          <div><dt>Invitations</dt><dd>48-hour validity</dd></div>
        </dl>
      </Card>
    </>}</RemoteState>
  </div>;
}
