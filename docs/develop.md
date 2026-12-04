# Developing Locally

Everything here runs on your **Mac/Pc** only — not the Pi!

## Prerequisites

- Python 3.9+ with the `momir_env` virtual environment
- Node.js + npm (for Vue, Vite, TypeScript and Sass)

## Frontend (Vue 3 + Vite)

The interface lives in `frontend/` and is served at `/`; Mo Admin lives at
`/admin`. Old `/v2` URLs redirect. See [frontend/README.md](../frontend/README.md).

```bash
# From the repo root:
npm ci --prefix frontend
npm run dev        # dev server on :5173, proxies /api + /static to Flask :8000
npm run build      # builds into app/static/v2/ (served by Flask at /)
```

## Python Environment

```bash
cd /path/to/Mo
source momir_env/bin/activate
python3 -m pip install -r requirements.txt
```

## Frontend styles

Shared styles live in `sass/` and are imported by `frontend/src/styles/main.scss`.
Vite bundles them with the Vue components. Never edit generated output directly.
Root-level `npm run build` and `npm run dev` delegate to the frontend package;
install dependencies with `npm ci --prefix frontend`.

## Running the Dev Server

### Flask + Vite (recommended)

Run both commands from the repo root. Start Flask in one terminal:

```bash
./run.sh
```

Start Vite in another terminal:

```bash
npm run dev
```

Open `http://127.0.0.1:5173`. Vite provides hot reload and proxies API and
static-library requests to Flask on port 8000.

### Flask only

```bash
./run.sh
```

## API Routes

Random-card GET endpoints below print as a side effect unless
`?preview_only=true` is supplied. Do not use them as harmless health checks.

### Cards
| Method | Route | Description |
|---|---|---|
| GET | `/api/card/<cmc>` | Random creature at this CMC |
| GET | `/api/card/random/<card_type>` | Random card of a given type |
| GET | `/api/card/<card_type>/<cmc>` | Random card of type at CMC |
| GET | `/api/image/<cmc>/<filename>` | Serve creature image |
| GET | `/api/image/<card_type>/<cmc>/<filename>` | Serve card image by type |
| GET | `/api/cards/search` | Search cards by query string |
| GET | `/api/stats` | Creature counts per CMC |

### Tokens
| Method | Route | Description |
|---|---|---|
| GET | `/api/tokens/search` | Search tokens by name/type |
| GET | `/api/token/<token_id>` | Token detail by ID |
| GET | `/api/token-image/<token_id>` | Serve token image |

### Avatars
| Method | Route | Description |
|---|---|---|
| GET | `/api/avatars` | List all avatars |
| GET | `/api/avatar-image` | Serve avatar image |

### Decklist
| Method | Route | Description |
|---|---|---|
| POST | `/api/decklist/lookup` | Look up cards in a decklist |
| GET | `/api/top8/index` | List saved top8 decklists |
| GET | `/api/top8/<format>/<filename>` | Fetch a specific decklist |

### Print
| Method | Route | Description |
|---|---|---|
| POST | `/api/print/card/<cmc>/<filename>` | Print a creature card |
| POST | `/api/print/card/<card_type>/<cmc>/<filename>` | Print card by type |
| POST | `/api/print/token/<token_id>` | Print a token |
| POST | `/api/print/avatar` | Print the avatar |
| POST | `/api/decklist/print` | Print a full decklist |

### Admin

Open `/admin` for library management and Wi-Fi setup. Set an admin password
from the repo root with `python3 -m app.importer.cli set-admin-password`
inside `momir_env`. See [v2-importer.md](v2-importer.md) for import behaviour,
validation and recovery, and [deploy.md](deploy.md) for Wi-Fi setup.

## Focused validation

```bash
python3 -m unittest discover -s tests
npm run build
```

Tests use temporary libraries and mocked external services; they do not prove
physical printer output or actual Pi Wi-Fi switching.

## Troubleshooting

**Port 8000 in use:**
```bash
python3 -m flask --app app run --port 9000
```

If using Vite, update its proxy target in `frontend/vite.config.ts` to match.

**Port 5000:** macOS uses it for AirPlay. Always use 8000 or higher.

**No cards found:** check that `app/data/card_text_index.json` and matching
`images_dithered/<type>/<cmc>/` images exist. Imported cards become searchable
without restarting Flask. See [update.md](update.md).

**App crashed:**
```bash
python3 -m flask --app app run --host 127.0.0.1 --port 8000 --debug
```
