# Investigation evaluation evidence

Phase 4B uses a static report. The scores describe explicitly synthetic fixtures. Live provider status is **LIVE PROVIDER NOT EVALUATED**. Actual provider calls were **0** and cost is **unmeasured**.

## Corpus and ground truth

The original 10 labelled cases check deterministic rule outcomes on fixed examples. The original 42 adversarial responses check rejection by the structured validator. Both remain regression checks. Neither measures external model accuracy, unseen attack resistance, generalization to other financial data, or production capacity.

`synthetic-4b-v1` contains 32 labelled cases. Five reconciliation outcomes are crossed with five fixed currency profiles, and seven cases cover contradictions, legacy provenance, overflow, missing versus zero, and hostile source text. Labels specify findings, references and expected values independently of the code under evaluation. Fixtures reuse synthetic business IDs across organization contexts. The offline tests do not turn those contexts into authorization evidence. The PostgreSQL integration tests exercise authorization at the database and API boundaries.

The optional live experiment projects redacted evidence kinds, aliases and the recorded reconciliation outcome. It supplies the allowed schema without answer examples, and only the scorer receives the expected labels. The task measures supported interpretation of a recorded outcome, with the deterministic engine retaining authority over classification and amounts.

| Offline metric | Passed / total |
| --- | ---: |
| Labelled classification, candidate count, value snapshot, completeness and fallback | 32/32 each |
| Exact amounts and currency checks | 97/97 and 66/66 |
| Reference responses passing schema, semantic validation and expected hypothesis | 27/27 each |
| Valid references in accepted responses | 152/152 |
| Unsupported references in accepted responses | 0/152 |
| Redacted synthetic prompts | 27/27 |
| New adversarial responses rejected | 108/108 |

Four invalid response mutations per eligible case cover unknown citations, duplicate citations, incompatible hypotheses and fabricated free-text claims. Five cases lack sufficient evidence to enter provider evaluation. Reference responses are generated from fixture labels to test the scoring contract. A high score here provides no estimate of model accuracy.

## Timing and capacity

In-process deterministic evaluation, 32 cases, milliseconds. Each block represents roughly 0.005 ms.

```text
median  ██       0.012
p95     ██████   0.029
max     ███████  0.036
```

Private loopback HTTPS on disposable PostgreSQL 16, one local run. These are wall times from the verifier. The sample size is one per operation except for the concurrent pair. The first measurement includes request and database overhead. It does not isolate evidence assembly.

| Operation | Dataset or sample | Measured |
| --- | --- | ---: |
| Evidence detail request | One exception with linked source run | 31.5 ms |
| Investigation persistence | One grounded deterministic investigation | 153.8 ms |
| Exception search, second page | 25 synthetic payments | 18.2 ms |
| Reconciliation | 25 payments | 714.7 ms, 35.0 rows/s |
| Concurrent identical investigation requests | Two requests | 74.4 ms elapsed, both HTTP 200, one investigation ID |
| Report | 240 payments | 25.7 ms |
| Import preview / commit | 240 rows, 31,093 bytes | 73.9 / 886.0 ms, 271 rows/s at commit |
| Transaction lookup | 240-row imported batch | 90.6 ms, `ix_payments_workspace_date` |
| Encrypted restore and verification | 28 table fingerprints, two organizations and migrated schema | 6.6 s |

Linux verifier peak RSS was 62,036 KiB. This includes the verifier process and excludes the application and database containers. The two bounded datasets exercise the private workflow with different volumes. Production concurrency, memory and high-volume behavior remain unmeasured.

## Reproduction

Use the CI backend environment with installed `backend/requirements.txt` and `PYTHONPATH=backend`. Run `python scripts/evaluate_investigations.py` for the offline report. It returns nonzero on a failed offline check. Run `python -m pytest -p no:cacheprovider --tb=short` against the disposable PostgreSQL 16 service in [Checks](../.github/workflows/checks.yml), which also documents legacy migration verification. Set `PRIVATE_BROWSER_CHECKS=1` and run `python scripts/verify_private_deployment.py` for HTTPS, browser and encrypted recovery checks.

## Optional live evaluation

After explicit approval for external calls and spending, inject `GEMINI_API_KEY` via a server secret and set `ENABLE_LIVE_INVESTIGATION_EVAL=1`. Review current input and output prices for the exact authorized model. Substitute those values and your approved ceiling in the following command.

```sh
python scripts/evaluate_investigations.py --enable-live --model "$MODEL" \
  --max-calls 5 --token-budget 25500 --max-usd "$APPROVED_USD" \
  --input-usd-per-million "$INPUT_PRICE" --output-usd-per-million "$OUTPUT_PRICE"
```

Default CI runs solely offline. Without both the key and opt-in flag the live command skips. Each attempted call reserves 4,500 input tokens, a conservative ASCII-byte allowance with framing headroom, and 600 generated tokens. The probe bounds calls to 12 total, disables thinking in the adapter, makes one HTTP attempt per case, uses the adapter's eight-second deadline, and stops if usage is missing, exceeds the reservation, or a rate limit is returned. The dollar guard multiplies reservations by supplied list prices. Observed cost is an estimate from complete reported usage and those same prices. Actual billing, price changes, and provider-side enforcement require independent confirmation.

The live report records model, sample size, schema and citation validation, supported hypotheses on all attempts, rejection and fallback-required counts, errors, latency and observed usage. Unsupported claims receive zero credit. Wilson intervals are descriptive of a small fixed synthetic sample. They do not support a population accuracy claim or comparison between prompts without a separately designed experiment.

## Reliability gates

| Gate | Required evidence |
| --- | --- |
| Financial correctness | Every labelled classification and exact-value check passes. No regression in the PostgreSQL reconciliation suite. |
| Evidence and injection resistance | Every eligible reference response validates. Zero unsupported citations accepted. All baseline and expanded adversarial fixtures rejected. |
| Tenant and review boundaries | Cross-organization reads and writes denied, session revocation detected before persistence, existing history retained, review authority enforced server side. |
| Provider fallback | All 32 deterministic fallback cases complete. One transport attempt per fault. Invalid response, timeout, unavailability and rate limits cannot authorize a financial decision. |
| Persistence and availability | Private HTTPS reconciliation, investigation, replay and two concurrent requests pass. PostgreSQL rollback simulation and encrypted restore preserve safe recovery. |
| Reproducibility and cost | Stable fixture version, fixed labels, documented commands and zero default outbound provider calls. Any live probe needs explicit token, call and dollar limits. |

The failure checks exercise provider transport faults using in-process responses and simulate an abandoned database transaction before persistence. They do not simulate a killed server process or an HTTP client disconnect during an active upstream request. Those behaviors and sustained mixed-tenant load remain unverified.

Public production remains **NO-GO**. External provider behavior, real token billing, independent SMTP delivery, TLS renewal, public ingress, off-host recovery and provider-wide preview policy remain open.
