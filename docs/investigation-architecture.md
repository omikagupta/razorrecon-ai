# Evidence-grounded investigation

## Baseline at Phase 3C

The existing exception endpoints share a deterministic intelligence service,
an optional Gemini provider, a JSON parser and persisted investigation
history. PostgreSQL already scopes exceptions and evidence to a verified
workspace, and reviewers control the final decision.

The earlier provider prompt consumed free-text descriptions. Its schema
allowed arbitrary citations and confidence scores, and used live heuristics
where a saved run result was unavailable. History lacked a source run,
evidence version, authenticated actor and idempotency key. Older exceptions
have no reliable run assignment. Timestamp proximity cannot establish one.

## Evaluation criteria fixed before implementation

The synthetic benchmark must classify every labelled deterministic case
correctly, preserve every tested exact decimal and currency, and produce
no output citations outside the package. Every structured adversarial
response in the fixture set must be rejected. Missing, conflicting or
oversized inputs must prevent provider use. The no-provider path must
complete for every fixture. Report latency as observed, without a
production service-level claim. Provider quality and cost require actual
provider calls and are outside deterministic benchmark scores.

## Package and result semantics

New exceptions link to the exact organization, run and payment result using
a composite foreign key. Evidence snapshots record typed amount, currency
and recorded tax fields as decimal strings. Relevant payments, orders,
fees, refunds, adjustments and every captured settlement candidate retain
source table and record IDs. The package includes stable local references,
source counts, an explicit omission count, exception state, schema version
and a SHA-256 fingerprint. It includes at most 60 source records and is
limited to a roughly 24 KiB canonical representation. Overflow never
selects a single candidate or permits an external call.

Only the saved result determines the outcome and comparable amount.
Amounts missing from the result stay unavailable. Recorded exposure for a
missing settlement is labelled separately from a known zero-value
settlement. Component records do not establish a fee, refund or tax policy.
Cross-currency outcomes offer no conversion without a verified rate.
Legacy records remain accessible, with source results and typed snapshots
marked unavailable wherever the older schema did not capture them.

## Advisory provider boundary

Browser investigations default to deterministic mode. A separately
approved server can set `LLM_PROVIDER=gemini`, `LLM_MODEL`, the
server-only `GEMINI_API_KEY`, and
`INVESTIGATION_EXTERNAL_ORGANIZATION` for one designated workspace. The
authenticated owner, admin or analyst must also opt in on each request
with `allow_external: true`. The disposable private drill never enables
this option. For an approved private deployment, pass these variables to
the API process through a separately managed environment or Compose
override. Never put a key into browser configuration or screenshots.

The outbound payload contains the saved outcome category, package-local
references and enumerated record kinds. It omits free text, source record
IDs, account data, merchant names, amounts and organization identifiers.
The provider chooses structured codes. The server verifies allowed labels,
cited IDs and required references and supplies the displayed text from a
fixed set of phrases. No provider-authored monetary values, confirmed
fraud statements, confidence scores or free-text explanations are accepted.
The hypothesis and next-step vocabulary is intentionally narrow. No
provider has write access to financial records or reviewer decisions.

Requests use an eight-second wall-clock deadline, one HTTP attempt,
4,500 ASCII input bytes, 600 output tokens and a 16 KiB response envelope.
PostgreSQL allows two concurrent external calls and charges a durable quota
before sending, with at most five attempts per UTC hour for the approved
organization. Timeout, quota, provider rate limit and invalid responses
fall back to deterministic analysis. No prompt or raw output is persisted.
Provider/model and token usage are recorded if returned in supported fields.
No real provider was exercised for this candidate, and cost is unmeasured.

## History, retries and verification

Investigations record the verified actor, evidence package, source run,
version, advisory/fallback status and timestamp. The server rechecks the
package while holding the exception row lock before persisting it. Repeating
the default request with the same actor, evidence and mode reuses history.
An optional `Idempotency-Key` allows an intentional new attempt, and replay
of that key returns the saved version. Concurrent identical work receives
409 until the first request finishes. The API returns 20 investigations per
page. Unversioned legacy records remain readable.

Revision `9adc870bf135` is additive and refuses downgrade after writing
package provenance or provider quota state. Roll forward or restore a
verified backup to a separate database. Updates to the investigation schema
require the current restricted runtime grants.

Run the labelled deterministic and contract benchmark with:

```sh
PYTHONPATH=backend python -m pytest -q -s tests/services/investigation/test_grounded_benchmark.py
```

It checks preservation of supplied reconciliation labels, explicit
missing/conflicting evidence, exact decimal handling, citation validation
and fallback behavior. Valid responses are synthetic contract fixtures,
not output measured from Gemini.
## Phase 4B evaluation

The [evaluation report](ai-evaluation.md) records independent synthetic labels, scoring denominators, transport fault tests and private capacity measurements. It also documents the separately gated live experiment.
