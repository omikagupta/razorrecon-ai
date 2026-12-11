# API reference

Base URL: `http://localhost:8000`. Interactive OpenAPI documentation is available at `/docs` while the backend is running.

Financial routes use the verified session's organization and membership. A missing or revoked session returns HTTP `401`, an insufficient role returns `403`, and an object outside the active organization returns `404`. An explicit local synthetic opt-in supports anonymous development access to the demo organization. See the [financial route permission matrix](workspace-isolation.md#route-permissions).

`GET /api/v1/health/ready` returns HTTP `200` when the database probe succeeds and `503` when it fails. `GET /api/v1/health/live` checks the process independently.

## Dashboard

| Method and path | Query/body | 200 response |
| --- | --- | --- |
| `GET /api/v1/dashboard/summary` | None | `transactions`, `financials`, and `exceptions` aggregates |
| `GET /api/v1/dashboard/exception-trends` | None | Counts grouped by exception type, severity, and status |

`/summary` returns:

```json
{
  "transactions": {"total": 0, "matched": 0, "amount_mismatch": 0, "missing_settlement": 0, "match_rate": 0.0},
  "financials": {"total_expected_amount": "0.00", "total_actual_settlement": "0.00", "total_difference": "0.00", "by_currency": {}, "unclassified_amounts": 0},
  "exceptions": {"total": 0, "open": 0, "resolved": 0, "escalated": 0, "resolution_rate": 0.0, "high_severity": 0, "critical_severity": 0}
}
```

## Exceptions

| Method and path | Query/body | 200 response |
| --- | --- | --- |
| `GET /api/v1/exceptions` | `status` or `status_filter`, `severity`, `exception_type`, `q` (case-insensitive literal search of exception and payment IDs, up to 100 characters), `page` (>=1), `page_size` (1-100) | Paginated `exceptions` list and filtered tenant total |
| `GET /api/v1/exceptions/analytics/summary` | None | Exception and financial analytics |
| `GET /api/v1/exceptions/{exception_id}` | Path ID | Exception, deterministic intelligence, evidence, reviews, audit logs |
| `GET /api/v1/exceptions/{exception_id}/investigations` | Path ID, optional `page` | Persisted investigation history, 20 versions per page |
| `POST /api/v1/exceptions/{exception_id}/investigate` | Path ID, optional `{"allow_external":true}` and `Idempotency-Key` | Exact-result evidence package, validated advisory report or deterministic fallback |
| `POST /api/v1/workspace/exceptions/{exception_id}/review` | JSON review request | Verified actor and resulting status |
| `POST /api/v1/exceptions/{exception_id}/review` | JSON review request plus unverified reviewer label | Local synthetic review and resulting status |

The list response has `total`, `page`, `page_size`, `pages`, and `exceptions`. Each exception contains `exception_id`, `transaction_id`, `exception_type`, `severity`, `status`, `confidence`, `description`, `created_at`, and `resolved_at`.

### Investigation response

```json
{
  "exception_id": "exc_123",
  "investigation_mode": "AI_ASSISTED",
  "ai_provider_status": "SUCCESS",
  "evidence_count": 3,
  "deterministic_analysis": {"classification": "AMOUNT_MISMATCH", "result_reference": "RUN"},
  "ai_analysis": {
    "summary": {"text": "The saved reconciliation outcome is amount mismatch.", "refs": ["RUN"]},
    "classification": "AMOUNT_MISMATCH",
    "hypotheses": [],
    "uncertainty": {"text": "The evidence does not establish a cause.", "refs": ["RUN"]},
    "next_steps": [{"text": "Compare the processor breakdown against recorded components.", "refs": ["RUN", "E1"]}],
    "unresolved_questions": [],
    "analysis_version": "4A.1"
  },
  "fallback_reason": null
}
```

`investigation_mode` is `AI_ASSISTED` or `DETERMINISTIC_FALLBACK`.
The API also returns saved version metadata, the authenticated actor where
recorded, and the evidence package under `context`. Provider errors are
reported as bounded status codes with safe explanations. Legacy responses
are still available in history. See the [version and retry contract](investigation-architecture.md).

### Review request

```json
{"action": "APPROVE", "reason": "Fee policy and source records verified."}
```

Allowed actions are `APPROVE`, `REJECT`, and `ESCALATE`. Only an `OPEN` exception may be reviewed; an invalid state returns `409`.
The authenticated endpoint obtains the reviewer UUID from the session.

## Reconciliation runs

| Method and path | Description |
| --- | --- |
| `POST /api/v1/reconciliation-runs` | Runs reconciliation and persists results, exceptions, evidence, and audit logs |
| `GET /api/v1/reconciliation-runs` | Lists run history |
| `GET /api/v1/reconciliation-runs/{run_id}` | Returns run metadata, results, status distribution, and financial summary |

An empty source dataset produces `400 RECONCILIATION_VALIDATION_ERROR` because there is no result set to persist. Unknown exception and run IDs return `404`. Unexpected processing errors return structured `500` responses.

Reuse an `Idempotency-Key` within the active organization to retrieve the
same run on a retry. Without a key, unchanged reconciliation inputs reuse the
same run. Dashboard and run responses provide currency-specific totals.
Combined amounts are null for mixed or unclassified currency data.
## Financial imports and transactions

All operations below require a verified organization session. Mutation
routes additionally require the configured Origin and an owner,
administrator or analyst role.

| Method | Route under `/api/v1` | Behavior |
| --- | --- | --- |
| GET | `/imports/templates/{kind}` | Download a CSV sample and exact header. |
| POST | `/imports/preview/{kind}` | Send `text/csv` bytes, up to 128 KiB, to persist a validated preview. |
| GET | `/imports?page=1` | Return 20 batches per page with actor IDs, timestamps, counts and validation summaries. |
| GET | `/imports/{id}` | Return status, up to 20 staged rows and safe row errors. |
| POST | `/imports/{id}/confirm` | Revalidate and commit the batch atomically. Inspect the persisted status before displaying success. |
| POST | `/imports/synthetic/load` | Send `{"confirmed":true}` to load the isolated evaluation dataset. |
| GET | `/transactions` | List payments by `page`, with optional `q`, `currency`, `status`, `start`, `end`, `import_id` and `outcome`. Dates are inclusive UTC calendar dates. |
| GET | `/transactions/{payment_id}` | Return amounts as exact strings, related records and linked exceptions and runs. |

A CSV with invalid fields returns an `invalid` batch and a row-level
summary. Unsupported media types return 415, oversized requests return 413,
and preview throttling returns 429. Foreign batch IDs and payment IDs follow
the same 404 path as missing records. Filters never select a different tenant.
See the [CSV field reference](financial-imports.md).

## Reporting and audit

| Method and path | Behavior |
| --- | --- |
| GET `/api/v1/reports` | Outcome counts and currency-denominated amounts, filtered by `start`, `end`, `currency` and optional `run_id`. |
| GET `/api/v1/reports/runs` | The 50 most recent organization runs for report selectors. |
| POST `/api/v1/reports/export/{overview\|transactions}` | Scoped CSV using the same filters. Exact Origin required, reviewer excluded, 1,000 rows and 256 KiB maximum. |
| GET `/api/v1/audit` | Owner, admin or auditor access. Filters include `page`, `start`, `end`, `actor`, `action` and `entity`. |

See [reporting semantics and export security](reporting.md).

## Organization management

| Method and path | Behavior |
| --- | --- |
| GET `/api/v1/organizations` | List active memberships for the account, paginated using `after`. |
| POST `/api/v1/organizations/switch` | Rotate the session into a verified target membership using `organization_id`. |
| GET, PATCH `/api/v1/organizations/settings` | Read the active workspace or rename it with owner authority. |
| GET `/api/v1/organizations/members` | Manager-only member page using `after`. |
| PATCH, DELETE `/api/v1/organizations/members/{id}` | Change a member's role or revoke membership, with `expected_role` as the edit precondition. |
| GET, POST `/api/v1/organizations/invitations` | Manager-only invitation listing and invitation creation. |
| POST `/api/v1/organizations/invitations/{id}/resend` | Rotate and resend an outstanding invitation. |
| DELETE `/api/v1/organizations/invitations/{id}` | Revoke an outstanding invitation. |
| POST `/api/v1/organizations/invitations/accept` | Accept a valid `token` while authenticated with the invited verified email. |
| GET `/api/v1/organizations/events` | Manager-only redacted team activity, paginated using `before`. |

Mutations require the configured Origin. Subject IDs and filters are not
organization authority. See [team roles and session lifecycle](team-and-invitations.md).
