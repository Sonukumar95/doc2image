# Doc2Image deployment

- Frontend: https://doc2image.pages.dev on Cloudflare Pages, deployed via Direct Upload.
- Word API: https://doc2image-api.onrender.com on Render Free, managed by the repository's `render.yaml` Blueprint.

## Build and publish the frontend

From `frontend`, run `npm ci`, `npm test`, and `npm run build`. Vite reads the public API URL and Word conversion flag from `.env.production`. In the existing Cloudflare Pages project, create a Production deployment and upload the contents of `frontend/dist`, including `_headers`.

## Configure the Word API

The Render Blueprint runs the Docker backend with one concurrent conversion and a single queued conversion. When recreating the service, set `ALLOWED_ORIGINS` to `https://doc2image.pages.dev`. If the API hostname changes, update `.env.production` and the `connect-src` directive in `frontend/public/_headers` before rebuilding.

Render generates `PERSONAL_ACCESS_SECRET`. Keep it in Render and keep `PERSONAL_ACCESS_ENABLED=true`. Authorized users enter the token in Doc2Image after choosing a Word file. Never put the token in Git or in a `VITE_*` variable.

After deploy, check `/health` on the Word API, verify that it rejects invalid tokens, and test PNG or JPEG downloads from a sample Word file on the live frontend. Test PDF conversion separately.
