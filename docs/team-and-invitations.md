# Organization settings, teams and invitations

Open **Settings** to view the immutable workspace ID, organization name,
your active role and workspace limits. Owners can rename the organization.
Changes are scoped to the organization in the verified session.

| Capability | Owner | Admin | Analyst | Reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| View settings and switch among own memberships | Yes | Yes | Yes | Yes | Yes |
| Rename the organization | Yes | No | No | No | No |
| View membership, pending invitations and team activity | Yes | Yes | No | No | No |
| Invite, resend or revoke analyst, reviewer and auditor invitations | Yes | Yes | No | No | No |
| Invite an administrator | Yes | No | No | No | No |
| Change or remove basic memberships | Yes | Yes | No | No | No |
| Assign owner or administrator authority or manage those memberships | Yes | No | No | No | No |

Owners assign owner status to an existing member through a role change.
The database and API preserve at least one existing owner. Role and removal
requests include the role the editor saw. Organization-level serialization
and the current-role check reject stale edits. Changing a role revokes the
member's sessions for that organization. Removing a membership deletes its
sessions through the composite foreign key. Memberships and sessions in
other organizations remain available.

## Invitation lifecycle

An owner or eligible admin selects an email and role in **Team**. The service
sends an email with an opaque invitation token in the URL fragment. The
database stores a SHA-256 digest of a random 32-byte token. Email contains
no financial records. An invitation expires after 48 hours and can be
accepted once, only by a verified account with the matching canonical email.

A new recipient creates and verifies an account, then reopens the original
email and signs in on the acceptance page. An existing account can sign in
directly on that page. Acceptance creates a membership in the invited
organization, and the recipient can explicitly open it. Creating an
account also creates its personal workspace under the existing account
lifecycle.

A workspace can have one pending invitation per email and up to 100 active
invitations. Sending a duplicate returns the same generic response and
sends no extra message. A resend rotates the token, resets its 48-hour
expiry and requires a 60-second cooldown. Invite and resend requests share
the five-attempt organization quota per 10-minute window and the existing
per-IP bound. Revocation invalidates the outstanding token immediately.
SMTP delivery remains best effort. The private capture verifies transmission
and the recipient flow in isolation. External delivery remains unverified.

## Workspace and session context

The Organization control lists memberships for the verified account in
bounded pages. Switching requires an active target membership and the
configured Origin. It rotates the cookie and retains the original session
expiry. The browser reloads the workspace and clears in-memory data, with
same-origin tab notification. Financial requests carry the expected
workspace as a mismatch precondition. The server authorizes using the
session and PostgreSQL scope. A saved detail link with a workspace marker
is blocked in a different active organization. A bare detail path resolves
inside the active organization.

A verified account with no memberships can sign in to accept an invitation.
It cannot query financial endpoints until it has a workspace. Credentials
and invite secrets never appear in Team activity. The append-only team
events record authenticated actor and subject IDs, action, role changes
where relevant and timestamps. Member email and pending invitation email
are visible only to team managers. The event viewer does not claim coverage
of historical actions that were never recorded.

## Database and rollback

Revision `80ae6dce5041` adds the invitation and event tables and the
identity-only session representation. Organization administration runs
through fixed security-definer functions using a live account session.
The account runtime has no direct access to organization, membership,
invitation or event tables. The finance runtime has no administrative
function grants. Financial RLS continues to bind each transaction to a live
session and matching active membership. An identity-only session has no
financial scope.

Apply migrations and the current private runtime grants together. The
upgrade preserves existing membership and financial records. Downgrade
refuses to discard invitation history, event history or identity-only
sessions. Roll forward or restore separately with the verified backup
procedure. Reapply grants for the corresponding application/schema version.
