# Reports, CSV exports and audit activity

Open **Reports** to filter payments by inclusive UTC payment date and
expected currency. Select a reconciliation run to view persisted outcomes,
or compare its category counts with a second run under the same filters.
Reports are computed on request. The selected run identifies the durable
source, so the application does not create a separate report ID.

## Financial semantics

| Scope | Included evidence |
| --- | --- |
| Live payments | Current payment inventory and the latest persisted result per payment. Payments without a result appear as not reconciled. The current refund, fee, tax and adjustment rows are included as separate totals. |
| Persisted run | Only that run's saved reconciliation results, filtered by the immutable payment timestamp. Later imports do not change the selected run's amounts or outcomes. Historical component totals are unavailable because the run did not snapshot them. |

Expected amounts and actual settlement amounts are grouped independently
by their own currency. A currency filter selects the payment or persisted
expected currency, so a cross-currency settlement can still appear in its
actual denomination. Missing denomination counts are shown separately.
Duplicate candidates contribute no actual settlement amount. The sum of
absolute differences includes only single-candidate results comparable in
the same currency. Refund, fee, tax and signed adjustment totals are
reported separately, with no netting. Reports do not recalculate outcomes.

## Export security

Use **Export overview CSV** or **Export transactions CSV** on an approved
scope. Selection and role checks occur on the server, and exports require
the exact application Origin. The CSV uses UTF-8, standard quoting, fixed
download names and exact decimal text. User-controlled text that could
start a spreadsheet formula is prefixed with an apostrophe. Typed monetary
values preserve their signs. The transaction export excludes merchant and
order data, credentials, review reasons and evidence contents.

Exports stop at 1,000 rows or 256 KiB, whichever comes first. Oversized
requests return 413 with instructions to narrow the filters. An eight-second
database statement timeout bounds report and audit queries. Download
responses are set to no-store. Audit records count generated or rejected
rows, and record the actor ID, event ID, timestamp, type and safe filters.
Generation does not prove the CSV was saved at the client.

## Permissions and audit coverage

| Capability | Owner | Admin | Analyst | Reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| Read organization reports | Yes | Yes | Yes | Yes | Yes |
| Download scoped CSVs | Yes | Yes | Yes | No | Yes |
| View audit metadata | Yes | Yes | No | No | Yes |

Audit activity projects existing import confirmations, persisted run status,
exception reviews and selected system events alongside append-only export
events. It exposes verified actor IDs where recorded and links to workspace
records. Historical run initiators, account authentication events and
legacy actions without verified identity are unavailable. Audit metadata
excludes account emails, raw CSV contents, token material and free-text notes.

The export audit table is tenant- and session-scoped. The workspace role can
insert and select, with no update or delete grants. Revision `67d401a2c335`
refuses downgrade once export events exist. Roll back compatible application
images independently and preserve the schema and audit history.
