# Mo v2 frontend (Vue 3 + Vite + TypeScript)

The Mo interface, served at `/`, with library management at `/admin`.
Old `/v2` bookmarks redirect to the equivalent current URLs.

## Development

Requires the Flask API running on port 8000 (`./run.sh` from the repo root):

```bash
cd frontend
npm install
npm run dev        # Vite dev server on http://localhost:5173
```

The dev server proxies `/api` and `/static` to Flask, so the app talks to
the real backend with hot module reload.

## Production build

```bash
npm run build      # type-checks, then builds into ../app/static/v2/
```

Flask serves the built app at `/` and `/admin` (routes in `app/app.py`); assets load
from `/static/v2/`. The build output is committed to Git and reaches the Pi
through the normal `scripts/deploy/deploy_pi.sh` rsync — the Pi needs no
Node.
