# Hardening experiment — 2026-12-30

Baseline main: b78f1ed6aea35af8cf7454fc04d4a5648de13675.
Branch: hardening/2026-12-30. Never merge or deploy without owner review.

## Observations and changes

- CI run 52278206649: backend tests passed, but pip-audit reported 20 advisory rows (10 unique advisory IDs) across python-multipart 0.0.22 and Starlette 0.50.0. FastAPI 0.128.2 resolved the older Starlette series.
- Upgrade and pin FastAPI 0.170.4, Starlette 1.11.2 and python-multipart 0.0.37. These versions installed together in a clean Python 3.12 virtualenv and are above the observed fix versions. No audit exemptions.
- CI frontend failed before E2E execution because ubuntu-latest resolved to Ubuntu 26.04, unsupported by the pinned Playwright. Use Ubuntu 24.04, install all three browsers and their system dependencies, keep 2 test workers to reduce cold-start contention.
- Keep npm ci and enforce audits; add explicit read-only CI permissions.
- Add multipart validation, macro archive, rate limit and MIME regression coverage.

## Local experiments

| Check | Baseline | Candidate |
|---|---|---|
| Backend pytest | 8 passed | 13 passed (real synthetic DOCX conversion included) |
| pip-audit | CI: 20 advisory rows | No known vulnerabilities found |
| Frontend build | Passed | Frontend source unchanged |
| Frontend unit tests | 20 passed | Frontend source unchanged |
| E2E first local run | 19 passed; 1 cold-start Chromium timeout; 10 WebKit failures (missing host libraries) | CI runner pinned; see subsequent run for final matrix |

Starlette warns that httpx-based TestClient is deprecated; tests still pass. Full three-browser GitHub Actions is the acceptance gate. See baseline-ci.md for pre-change evidence. No production credentials, private documents or real customer data used. Do not publish raw logs or private code as training data without review.

Second local E2E run with two workers: **20/20 passed** across Chromium and Firefox. WebKit remains blocked locally by missing libgtk-4, libgraphene and libwoff2dec. Frontend npm audit: zero vulnerabilities.
