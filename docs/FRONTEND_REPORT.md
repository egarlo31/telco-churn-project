# Frontend report - Telco Churn AI dashboard

## Overview

A React single-page application for the Telco Churn platform. It talks to the
existing Spring Boot API through an Nginx reverse proxy; it never calls FastAPI
or PostgreSQL directly and never computes a prediction locally.

**Browser URL (local deployment): http://localhost:3000**

## Stack

| Concern | Technology | Version |
|---|---|---|
| UI | React | 19.3.1 |
| Language | TypeScript (strict) | 6.0.3 |
| Build | Vite | 8.4.4 |
| Styling | Tailwind CSS | 4.3.5 |
| Forms | React Hook Form | 7.94.0 |
| Validation | Zod | 4.6.7 |
| Unit tests | Vitest + Testing Library | 5.1.2 |
| E2E | Playwright | 1.66.1 |
| Server | Nginx (unprivileged image) | 1.27-alpine |
| Runtime | Node.js | 22 |

All dependencies are pinned exactly in `frontend/package.json` and locked in
`frontend/package-lock.json`.

## Architecture

```
Browser
  |
  v
Nginx (frontend, 127.0.0.1:3000)
  |-- /            -> React SPA (static build)
  |-- /model-info/ -> read-only artifact JSON/CSV baked into the image
  |-- /api/        -> Spring Boot:8080  (Authorization header forwarded)
                          |
                          v
                     FastAPI:8000 -> PostgreSQL
```

- `frontend/nginx.conf.template` (rendered at start; upstream from `API_UPSTREAM`, default `springboot:8080`) proxies `/api/`, explicitly
  forwarding `Authorization`, and adds a strict CSP plus
  nosniff / DENY / no-referrer headers.
- Only the frontend (3000) and Spring Boot (8080) are published, both bound to
  `127.0.0.1`. FastAPI and PostgreSQL remain internal.
- The image is built from the repository root so the verified artifacts can be
  copied read-only into `/model-info/`.

## Features

### Authentication
- Login screen validating the credentials against a protected Spring endpoint.
- HTTP Basic credentials live in React state only - no localStorage, no
  sessionStorage, no cookies. A page reload logs the user out by design.
- Logout clears the in-memory credential and returns to the login screen.
- Any 401 from the API clears the session.
- Passwords are never logged or rendered.

### Dashboard
- System health (`/api/health`, public).
- Customer count from the paginated API (`totalElements`).
- Served model summary (calibration method, threshold, test ROC-AUC).
- Sidebar navigation and mobile navigation.

### Customer management
- Paginated table (10 per page) with contract, tenure, charges, internet
  service and churn label.
- Create, edit and delete (with confirmation); delete cascades predictions in
  PostgreSQL.
- Client-side Zod validation plus server-side Jakarta Validation errors
  mapped back to the corresponding fields.
- Empty, loading and error states.

### Churn prediction
- Full 19-feature form, reusing the customer form component.
- Two explicit modes: **Existing customer** (search by ID and load) and
  **New customer** (create).
- Loading an existing customer populates all 19 model features; the customer ID
  is locked.
- Requesting a prediction never writes customer data. Editing requires an
  explicit **Save changes**; **Discard changes** restores the stored values.
- The Predict button is disabled while the form is dirty, so an edited but
  unsaved value can never silently disagree with the prediction.
- Unsaved changes trigger a confirmation when switching modes or loading
  another customer, and a browser warning on reload/close.
- The Customers table has a per-row **Predict** action that navigates to this
  page with the customer preloaded.
- Real `POST /api/predictions` request through Spring Boot.
- Result card shows the calibrated probability, predicted class, decision
  threshold, request ID, prediction ID, model version and timestamp.
- Probability gauge with the decision threshold marker.
- 502/504 responses are shown as inference-service errors; 401 logs out.
- Nothing is displayed until the backend responds.

### Model information
- Read at runtime from `/model-info/decision_threshold.json`,
  `evaluation_metrics.json`, `calibration_selection.json` and
  `shap_global_importance.csv`.
- Metric table with separate **OOF (training, cross-fitted)** and
  **Test (single final pass)** columns for ROC-AUC, average precision, Brier,
  log loss and ECE.
- Calibration method, served threshold, F1-optimal threshold, raw cost minimum
  and the hypothetical FP/FN costs.
- Global SHAP importance bars.
- Explicit note that the test set was exposed once during development.

## Design and accessibility

- Dark theme only, sidebar layout, responsive from mobile to desktop.
- System font stack, no external assets (CSP-friendly).
- Every form control has a label; errors use `role="alert"`; the gauge exposes
  an `aria-label` with the numeric values.
- Focus-visible outlines, semantic headings, tables and navigation with
  `aria-current`.
- Loading, empty, error and success states for every asynchronous view.

## Testing

| Check | Command | Result |
|---|---|---|
| ESLint | `npm run lint` | passed (0 warnings) |
| TypeScript strict | `npm run typecheck` | passed |
| Unit tests (Vitest) | `npm test` | **30 passed** |
| Production build | `npm run build` | passed (380 kB JS / 24.6 kB CSS, gzip 116 kB / 5.4 kB) |
| Playwright E2E | `make test-e2e` | **11 passed** on an isolated four-service stack |

Unit tests cover Basic-auth encoding (including UTF-8), the Zod customer
schema, the API client (auth header, 401/400/502 mapping, 204), model-info
parsing, the probability gauge, prediction-page loading/population, the
predict-without-write guarantee, dirty-form guards, explicit saves, the new
customer flow and the Customers table Predict action.

Playwright tests (against the real stack on ports 13000/18080, separate
Compose project and volume):

1. invalid credentials are rejected;
2. valid credentials show the dashboard;
3. a customer is created, a real prediction is requested, the displayed
   probability matches the persisted prediction (read back through the API),
   and the customer is deleted;
4. invalid form input is rejected before any request;
5. a 502 from the inference path is displayed without a fabricated result;
6. logout clears the session and storage;
7. an existing customer is loaded and all 19 features are populated;
8. a real prediction is generated and the customer record is byte-identical
   before and after;
9. the Customers table Predict action preloads the customer;
10. a nonexistent customer ID shows an error;
11. prediction is blocked while the form is dirty, and discarding restores the
    stored values.

The isolated stack is created and destroyed by
`scripts/run_frontend_e2e.sh`; the running development stack is never touched.

## Docker and Compose

- `frontend/Dockerfile`: Node build stage + unprivileged Nginx (UID 101).
- Fourth service in `compose.yaml`, health-checked on `/healthz`,
  `depends_on` Spring Boot being healthy.
- `make deploy-local` starts all four services; `docker compose -f compose.yaml
  -f compose.dev.yaml up -d` additionally publishes PostgreSQL and FastAPI for
  development.
- `tests/audit/compose.frontend.yaml` provides isolated ports for E2E.

## CI integration

- `Frontend tests and build` job: npm ci, lint, typecheck, Vitest, production
  build.
- `Docker builds` job builds the frontend image and validates the Compose file.
- `Compose integration` job starts the four services and runs the Playwright
  suite in the browser after the API smoke tests.

## Limitations

- Single static Basic-auth user; no roles, refresh tokens or SSO.
- Credentials are lost on reload (intentional, in-memory only).
- HTTP locally; TLS is only configured (not verified) at the AWS ALB.
- The model-info files are baked into the image at build time, so a new
  artifact requires rebuilding the frontend image (`make deploy-local` does).
- Nginx resolves the Spring upstream at container start; if Spring is replaced,
  Nginx should be restarted.
- No i18n, no dark/light toggle, no virtualized tables (unnecessary at this
  scale).
- Browser E2E was verified locally against Docker; it has not been executed on
  GitHub Actions.
