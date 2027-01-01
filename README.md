# Doc2Image

Privacy-focused PDF and Word to PNG/JPEG utility. React + TypeScript + PDF.js render PDFs in the browser; FastAPI + LibreOffice convert Word files to PDF only when explicitly requested. Supports per-page previews, configurable DPI, PNG/JPEG downloads, and ZIP packaging. No database, analytics, or paid APIs.

## Local development (macOS / Linux)

Install Git, Node.js 22, and Python 3.12. For Word conversion, also install LibreOffice Writer (macOS: `brew install --cask libreoffice`; Debian/Ubuntu: `sudo apt install libreoffice-writer`) and appropriate fonts. Docker is optional. On macOS, add `/Applications/LibreOffice.app/Contents/MacOS` to PATH if needed.

From the repository root:

```sh
cd frontend
cp .env.example .env.local
npm ci
npm run dev
```

Open http://localhost:5173. PDFs work without a backend. For Word conversion, open a second terminal from the repository root:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PERSONAL_ACCESS_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Use this local-only token in the website; never commit it.
uvicorn app.main:app --reload --no-access-log
```

Health: http://localhost:8000/health. API: http://localhost:8000/api/v1/convert/word-to-pdf. Environment example files are documentation; export variables explicitly or source a trusted local environment file.

Docker is optional: export a local `PERSONAL_ACCESS_SECRET` first, then run `docker compose up --build` at the repository root. Compose applies Render-like CPU/RAM caps to the backend. Never put credentials in frontend `VITE_*` variables.

### Offline or isolated development

After obtaining dependencies and PDF.js assets from available package mirrors, PDF conversion does not require an internet connection. Word conversion requires an available local LibreOffice installation; use PDF-only mode if LibreOffice cannot be provided. Do not use real documents, production credentials, or live services during local testing.

The committed `frontend/.env.production` contains public deployment configuration, not secrets. To produce a local preview build without targeting the hosted API, explicitly override its base URL:

```sh
# From frontend/
VITE_API_BASE_URL=http://localhost:8000 npm run build
npm run preview
```

Without a local Word service, add `VITE_WORD_CONVERSION_ENABLED=false` to the build command (or set it in `.env.local` for the dev server). Package installation may still require a mirror; LibreOffice and browser dependencies may be unavailable in restricted environments.

## Testing

Backend (from `backend/`, with the virtual environment active):

```sh
pip install -r requirements-dev.txt
python -m pytest -q
```

Frontend (from `frontend/`):

```sh
npm ci
npm test
VITE_API_BASE_URL=http://localhost:8000 npm run build
npx playwright install chromium firefox webkit
npx playwright test --workers=2
```

Playwright may require additional system browser libraries. Test documents are generated synthetically; do not use private documents or production credentials.

## Status

The main-branch [CI run on December 30, 2026](https://github.com/Sonukumar95/doc2image/actions/runs/52729251007) completed successfully:

- Backend: 13 tests passed, including synthetic DOCX conversion; pip-audit reported no known vulnerabilities at the time of the run.
- Frontend: production build succeeded, 20 unit tests passed, and npm audit reported zero vulnerabilities at the time of the run.
- Browser E2E: 30 tests passed across Chromium, Firefox, and WebKit.

The frontend lockfile is committed and CI checks the build, tests, and dependencies. This is not a security certification or a live-deployment verification. Public service hardening, larger/complex document coverage, resource management, cancellation and failure recovery, and visual regression testing remain areas for improvement. See [implementation plan](docs/implementation-plan.md), [security limitations](docs/security.md), and [deployment guide](docs/deployment.md).

## License

Project source is licensed under the [MIT License](LICENSE). Third-party dependencies and bundled assets retain their own license terms; see [THIRD_PARTY.md](THIRD_PARTY.md).
