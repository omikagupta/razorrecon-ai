# Maritime Ledger website and workspace

RazorRecon AI runs the reconciliation system. Maritime Ledger is its public-facing product website and authenticated workspace. Both are served by the existing React 19 and Vite frontend.

| Entry | Purpose |
| --- | --- |
| `/` | Product overview and interactive, labelled synthetic preview |
| `/platform`, `/solutions`, `/how-it-works` | Financial workflow, use cases, and technical capabilities |
| `/security`, `/docs`, `/about`, `/contact` | Verified safeguards, setup and API guide, project background, and repository issue reporting |
| `/app` | Reconciliation dashboard |
| `/app/exceptions`, `/app/exceptions/:exceptionId` | Exception queue, details, evidence, investigations and review |
| `/app/runs`, `/app/runs/:runId` | Reconciliation history and per-currency result detail |
| `/login`, `/register`, `/forgot-password`, `/verify-email`, `/reset-password`, `/account` | Existing verified account and browser session flows |

Legacy `/exceptions` and `/runs` URLs redirect to the corresponding `/app` path and retain the original object ID, query and fragment. The homepage is the public product entry. Same-origin `/api/v1` requests and backend permission checks remain in effect. The anonymous local demo is available only when the operator explicitly enables it through the existing development configuration.

The workspace exposes real dashboard, reconciliation, exception, evidence and audit data. An owner, admin or analyst can run reconciliation and request investigations, and only a reviewer can submit authenticated reviews. The synthetic demo's explicit local mode can use the existing unverified review flow. The public preview never fetches organization data. It shows an illustrative payment batch, independent of account state. There are no live payment-provider connections, public imports, reports, exports or submission endpoints. Contact links to GitHub Issues and account recovery.

## Design tokens

| Token | Value |
| --- | --- |
| Maritime Navy | `#102B3F` |
| Petrol Teal | `#176B70` |
| Sea Glass | `#B7D8CF` |
| Pearl | `#F3F5F2` |
| Slate | `#647786` |
| White | `#FFFFFF` |

Self-hosted IBM Plex Sans is used for display and interface text. IBM Plex Mono is used for identifiers and monetary values. The frontend has a light theme, responsive navigation, visible keyboard focus, overflow-contained data tables, reduced-motion support, and shared controls in `frontend/src/components/ui.jsx`. Public and workspace route modules load separately. Fonts and scripts are served locally under the existing CSP.

## Verification

```sh
cd frontend
npm ci
npm test
npm run lint
npm run build
npm audit --audit-level=high
npx playwright install chromium
npm run test:e2e
```

Run `PRIVATE_BROWSER_CHECKS=1 python scripts/verify_private_deployment.py` from the repository root to include the actual TLS browser workflow. In PowerShell, set `$env:PRIVATE_BROWSER_CHECKS = '1'` before invoking the script. The test uses a disposable certificate pin and temporary account credentials. It executes a real reconciliation inside the isolated organization. Playwright saves the public page, mobile and dashboard screenshots under `frontend/test-results/screenshots/`.
