# Doc2Image

Private PDF and Word to PNG/JPEG utility. React + TypeScript + PDF.js on the client; FastAPI + LibreOffice for Word only. No database, analytics, or paid APIs.

## Local development (macOS / Linux)
Install Git, Node.js 22, Python 3.12, and LibreOffice Writer (macOS: `brew install --cask libreoffice`; Debian/Ubuntu: `sudo apt install libreoffice-writer`). Docker Desktop or Docker Engine + Compose is optional. On macOS add `/Applications/LibreOffice.app/Contents/MacOS` to PATH if needed.

```sh
cd frontend
cp .env.example .env.local
npm install # first run only: generates package-lock.json; review and commit it
npm ci
npm run dev
```
Open http://localhost:5173. PDFs work without backend. In a second terminal:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PERSONAL_ACCESS_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Keep the token for entry in the website; don't commit it.
uvicorn app.main:app --reload --no-access-log
```
Health: http://localhost:8000/health. API: http://localhost:8000/api/v1/convert/word-to-pdf. Environment example files are documentation; export variables explicitly or source a trusted local environment file.

Docker: export PERSONAL_ACCESS_SECRET first, then `docker compose up --build` at repository root. Compose deliberately applies Render-like CPU/RAM caps to backend. No credentials in frontend.

## Testing
`cd backend && pip install -r requirements-dev.txt && python -m pytest -q`. `cd frontend && npm test && npm run build && npx playwright install && npx playwright test`.

## Status
Backend real integration verified locally. Frontend registry access was blocked during creation: no lockfile, build, browser run, dependency audit or hosted smoke test has been completed. CI is provided, but run it before deployment. This is an initial implementation, not a security-certified public service. See docs/implementation-plan.md for remaining acceptance gaps.
