import { useState } from "react";
import { Alert, Badge, Button, Card, Input, Table } from "../components/ui.jsx";
import { organizationRequest } from "../services/api.js";
import { readable, useRemote } from "../services/workspaceQuery.js";
import { RemoteState } from "./FinancialWorkspace.jsx";

const basicRoles = ["analyst", "reviewer", "auditor"];
const allRoles = ["owner", "admin", ...basicRoles];
const members = cursor => organizationRequest("/members" + (cursor ? "?after=" + cursor : ""));
const invitations = cursor => organizationRequest("/invitations" + (cursor ? "?after=" + cursor : ""));
const events = cursor => organizationRequest("/events" + (cursor ? "?before=" + cursor : ""));
const timestamp = value => new Date(value).toLocaleString();

function TeamList({ title, loader, children }) {
  const [cursor, setCursor] = useState(null);
  const [history, setHistory] = useState([]);
  const [result, retry] = useRemote(loader, cursor);
  return <Card><h2>{title}</h2>
    <RemoteState result={result} retry={retry}>{data => <>
      {children(data)}
      {(history.length > 0 || data.next_cursor) && <div className="ml-actions ml-review-actions">
        <Button variant="secondary" disabled={!history.length} onClick={() => {
          setCursor(history.at(-1)); setHistory(history.slice(0, -1));
        }}>Previous {title.toLowerCase()} page</Button>
        <Button variant="secondary" disabled={!data.next_cursor} onClick={() => {
          setHistory([...history, cursor]); setCursor(data.next_cursor);
        }}>Next {title.toLowerCase()} page</Button>
      </div>}
    </>}</RemoteState>
  </Card>;
}

function MemberActions({ row, actorRole, busy, mutate }) {
  const [role, setRole] = useState(row.role);
  const [removing, setRemoving] = useState(false);
  const allowed = actorRole === "owner" || basicRoles.includes(row.role);
  if (!allowed) return <span>Owner-managed</span>;
  return <div className="ml-team-actions">
    <form onSubmit={event => {
      event.preventDefault();
      mutate("/members/" + row.id, "PATCH", { expected_role: row.role, role }, "Member role updated.");
    }}>
      <select aria-label={"Role for " + row.email} value={role} onChange={event => setRole(event.target.value)} disabled={busy}>
        {(actorRole === "owner" ? allRoles : basicRoles).map(option => <option key={option} value={option}>{readable(option)}</option>)}
      </select>
      <Button type="submit" variant="secondary" disabled={busy || role === row.role}>Save role</Button>
    </form>
    {removing ? <div className="ml-actions">
      <Button disabled={busy} onClick={() => mutate("/members/" + row.id, "DELETE", { expected_role: row.role }, "Membership revoked.")}>Confirm removal</Button>
      <Button variant="secondary" onClick={() => setRemoving(false)}>Cancel</Button>
    </div> : <Button variant="secondary" disabled={busy} onClick={() => setRemoving(true)}>Remove</Button>}
  </div>;
}

export default function Team() {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [revision, setRevision] = useState(0);
  const [profile, retry] = useRemote(members, null);
  const actorRole = profile?.data?.role;
  async function mutate(path, method, payload, message) {
    setBusy(true);
    setNotice(null);
    try {
      const result = await organizationRequest(path, method, payload);
      setNotice({ message: result?.message ?? message });
      setRevision(value => value + 1);
    } catch (error) {
      setNotice({ error: error.message });
      if (error.status === 409) setRevision(value => value + 1);
    } finally { setBusy(false); }
  }
  return <div className="ml-record-page">
    <header className="page-header"><div><h1>Team</h1><p>Manage membership and invitations for your active organization.</p></div></header>
    {notice?.error && <Alert title="Team update could not be completed"><p>{notice.error}</p></Alert>}
    {notice?.message && <p className="ml-record-notice" role="status">{notice.message}</p>}
    <RemoteState result={profile} retry={retry}>{() => <>
      <Card><h2>Invite a teammate</h2><p>They must verify the invited email address and sign in before accepting.</p>
        <form className="ml-record-filters" onSubmit={event => {
          event.preventDefault();
          mutate("/invitations", "POST", Object.fromEntries(new FormData(event.currentTarget)));
        }}>
          <Input label="Teammate email" name="email" type="email" required maxLength={254} />
          <div className="ml-input"><label htmlFor="invited-role">Invitation role</label>
            <select id="invited-role" name="role">{(actorRole === "owner" ? [...basicRoles, "admin"] : basicRoles)
              .map(role => <option key={role} value={role}>{readable(role)}</option>)}</select>
          </div>
          <Button type="submit" disabled={busy}>Send invitation</Button>
        </form>
      </Card>
      <TeamList title="Members" loader={members} key={"members-" + revision}>{data => data.items.length ?
        <Table caption="Organization members" headings={["Email", "Role", "Status", "Manage"]}>
          {data.items.map(row => <tr key={row.id}><th scope="row">{row.email}</th><td><Badge>{readable(row.role)}</Badge></td>
            <td>{readable(row.status)}</td><td><MemberActions row={row} actorRole={actorRole} busy={busy} mutate={mutate} /></td>
          </tr>)}
        </Table> : <p>No members on this page.</p>}</TeamList>
      <TeamList title="Invitations" loader={invitations} key={"invites-" + revision}>{data => data.items.length ?
        <Table caption="Outstanding invitations" headings={["Email", "Role", "Status", "Expires", "Manage"]}>
          {data.items.map(row => <tr key={row.id}><th scope="row">{row.email}</th><td>{readable(row.role)}</td>
            <td>{readable(row.state)}</td><td>{timestamp(row.expires_at)}</td><td>
              {actorRole === "owner" || row.role !== "admin" ? <div className="ml-actions">
                <Button variant="secondary" disabled={busy} onClick={() => mutate("/invitations/" + row.id + "/resend", "POST")}>Resend</Button>
                <Button variant="secondary" disabled={busy} onClick={() => mutate("/invitations/" + row.id, "DELETE", null, "Invitation revoked.")}>Revoke invitation</Button>
              </div> : "Owner-managed"}
            </td>
          </tr>)}
        </Table> : <p>No outstanding invitations.</p>}</TeamList>
      <TeamList title="Team activity" loader={events} key={"events-" + revision}>{data => data.items.length ?
        <Table caption="Team activity" headings={["Time", "Action", "Actor ID", "Subject ID", "Role change"]}>
          {data.items.map(row => <tr key={row.id}><td>{timestamp(row.created_at)}</td><th scope="row">{readable(row.action)}</th>
            <td><code>{row.actor_id}</code></td><td><code>{row.subject_id}</code></td>
            <td>{[row.old_role, row.new_role].filter(Boolean).map(readable).join(" → ") || "—"}</td></tr>)}
        </Table> : <p>No team activity has been recorded.</p>}</TeamList>
    </>}</RemoteState>
  </div>;
}
