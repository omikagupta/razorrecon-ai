# Financial CSV imports

Verified users can open **Imports → New import**, choose a record type,
download its sample template, and submit a UTF-8 CSV. Review the preview and
validation summary before confirming. After a successful commit, open the
batch's transactions or run reconciliation from the workspace dashboard.

Each upload accepts one record type, an exact ordered header, at most 500 data
records and at most 128 KiB. UTF-8 BOM and standard CSV quoting are supported.
All columns listed below are required. The browser uses the filename only
to check the extension. It sends CSV bytes as `text/csv` and the server
neither accepts a remote URL nor stores the original file or filename.

| Record type | Required fields in order |
| --- | --- |
| Payments | `payment_id,order_id,merchant_id,merchant_name,order_amount,order_status,amount,currency,status,payment_timestamp` |
| Settlements | `settlement_id,payment_id,merchant_id,amount,currency,settlement_timestamp` |
| Refunds | `refund_id,payment_id,order_id,amount,status,refund_timestamp` |
| Fees | `fee_id,payment_id,fee_type,amount,created_at` |
| Taxes | `payment_id,amount` |
| Adjustments | `adjustment_id,payment_id,adjustment_type,amount,created_at` |

- Identifiers are case-sensitive, 1–50 characters long and use ASCII letters,
  digits, dots, hyphens or underscores, starting with a letter or digit.
  Status and type codes use uppercase letters, digits and underscores.
- Amounts use exact decimal values with up to 16 integer and two fractional
  digits. Only adjustments permit negative amounts. Supported currencies
  are AUD, CAD, CHF, EUR, GBP, HKD, INR, JPY, NZD, SGD and USD. JPY requires
  whole amounts. Refunds, fees, taxes and adjustments inherit payment
  currency. Settlements keep their own currency to surface mismatches.
- Timestamps accept ISO 8601 with seconds and an explicit UTC offset, such as
  `2026-01-01T12:00:00Z`. They are normalized to UTC.
- Payment rows declare the associated merchant and order. The import creates
  missing parents from those values and verifies existing parents match.
  Import payments before dependent records. A settlement's merchant or
  refund's order must match its payment.
- A tax row adds one immutable total tax amount for a payment whose legacy
  inline tax is zero. Tax appears in payment detail and new evidence.
  The deterministic reconciliation engine continues to compare its existing
  inputs. Tax creates no settlement movement or automatic deduction.

Business IDs are scoped to the authenticated organization. Duplicate IDs
within a file and any differing batch that reuses an existing financial ID
block confirmation. Identical bytes uploaded again recover the same batch.
Confirmation is serialized within the organization, revalidates all rows
and commits financial records, provenance and audit events together.

Previews return up to 20 parsed rows and row-numbered validation issues.
Unconfirmed parsed rows are stored in the workspace batch. A successful
commit clears staged rows and retains the batch, audit actor and record
provenance. Each workspace can create 20 distinct CSV previews per hour.

The evaluation dataset requires an explicit confirmation and creates one
labelled payment and five related records in the signed-in organization.
It is replay-safe and does not grant access to the shared development demo.

## Workspace permission matrix

| Operation | Owner | Administrator | Analyst | Reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| View transactions, import history and import detail | Yes | Yes | Yes | Yes | Yes |
| Download templates | Yes | Yes | Yes | Yes | Yes |
| Preview, confirm or load synthetic data | Yes | Yes | Yes | No | No |
| Run reconciliation | Yes | Yes | Yes | No | No |
| Record an exception review | No | No | No | Yes | No |

The explorer returns 20 payments per page. Search matches identifier prefixes
for payment, order and merchant IDs. Filtering by reconciliation outcome
uses the latest persisted result. Details show up to 20 recent rows per
related record type and link to exception evidence and runs.
