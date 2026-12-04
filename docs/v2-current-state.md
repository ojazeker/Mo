# Mo v2 — Current State Audit (Phase 0)

**Historical Phase 0 snapshot**, audited on branch `v2` in December 2026,
before implementation. References to the legacy JS frontend, templates and
old commands below describe that baseline; those frontend files have since
been removed. This is not a current setup guide.

For current instructions, see [develop.md](develop.md), [deploy.md](deploy.md)
and [v2-importer.md](v2-importer.md). The companion
[v2-import-workflow.md](v2-import-workflow.md) records the original import
trace, measurements and recommendation.

## 1. Stack overview

| Layer | Technology |
|---|---|
| Backend | Flask 3.1.3 (Python, venv `momir_env`), Pillow, requests, ijson, pyserial |
| Frontend | Vanilla ES modules bundled with esbuild → `app/static/js/mo.min.js` |
| Styles | Sass (`sass/site.scss`) → `app/static/css/style.css` |
| Templates | Jinja2: `app/templates/index.html` + 7 window snippets |
| Runtime host | Raspberry Pi Zero 2 W (512 MB RAM), systemd service `momir`, nginx on port 80 |
| Printer | 58 mm ESC/POS thermal, 384 dots wide, `/dev/usb/lp0` (serial fallbacks) |
| Build machine | Mac/PC — all data/image pipeline work runs here, never on the Pi |

## 2. Application structure

```text
app/
  app.py            Flask app factory-less entry; registers 8 blueprints
  helpers.py        Shared state: lazy-loaded card index + token data, print helpers
  utils.py          Card/token data loading, image lookup, token search
  printer.py        ESC/POS raster driver (GS v 0), device auto-detection
  netswitch.py      GPIO14 switch → WiFi mode, GPIO15 LED (boot-time service)
  data/             Runtime JSON: card_text_index.json, token_data.json, avatar_rules.json
  routes/           One blueprint per feature (see below)
  templates/        index.html + snippets/window-*.html (one per feature window)
  static/           Built CSS/JS output, fonts, icons (committed to Git)
js/                 Source ES modules (main.js + 10 modules, ~1.1k lines)
sass/               Source styles
scripts/build/      Desktop-only data/image pipeline (see import workflow doc)
scripts/deploy/     deploy_pi.sh (rsync), install_momir_service.sh, network switch
cards_json/         MTGJSON source data (desktop only, excluded from deploy)
images/             Full-colour JPGs (5.8 GB, desktop only, excluded from deploy)
images_dithered/    Printable 1-bit BMPs (910 MB — the only images on the Pi)
deck_lists/         Saved MTGTOP8 decklists + index.json
```

## 3. Flask routes

All API routes are registered in [app.py](../app/app.py) via blueprints.
`GET /` renders the single-page `index.html`. The full route table is kept in
[develop.md](develop.md); summary by blueprint:

| Blueprint | File | Routes |
|---|---|---|
| cards | `routes/cards.py` | `GET /api/card/<cmc>`, `/api/card/random/<type>`, `/api/card/<type>/<cmc>`, `/api/image/...` |
| search | `routes/search.py` | `GET /api/cards/search?q=` (12-result cap) |
| tokens | `routes/tokens.py` | `GET /api/tokens/search`, `/api/token/<id>`, `/api/token-image/<id>` |
| avatars | `routes/avatars.py` | `GET /api/avatars`, `/api/avatar-image?name=` |
| decklist | `routes/decklist.py` | `POST /api/decklist/lookup` (max 300 names) |
| top8 | `routes/top8.py` | `GET /api/top8/index`, `/api/top8/<format>/<file>` |
| stats | `routes/stats.py` | `GET /api/stats` |
| print | `routes/print.py` | `POST /api/print/card/...`, `/api/print/token/<id>`, `/api/print/avatar`, `/api/decklist/print` |

Behavioural notes:

- `GET /api/card/...` **prints as a side effect** unless `?preview_only=true`
  is passed (Momir flow: fetching a random card auto-prints it).
- All printing is fire-and-forget: routes spawn a daemon `threading.Thread`
  around `print_image()` and return immediately. There is **no job status,
  no queue, no error feedback to the client** — print failures only reach
  stdout/journald.
- There is **no authentication** anywhere; anyone on the local network can
  print. Acceptable for current features, not for v2 admin actions.
- Decklist printing loops synchronously inside one thread; continuous/
  double-sided output relies on this strict ordering.

## 4. Runtime data formats

| File | Format | Size | Notes |
|---|---|---|---|
| `app/data/card_text_index.json` | JSON list, 32,812 entries | ~10 MB | name, type, `card_type` slug, manaValue, manaCost, text, power/toughness, setCode. Loaded fully into memory on first use; all searches are linear scans. |
| `app/data/token_data.json` | JSON list | ~1 MB | Scryfall id + oracle_id keyed token metadata with precomputed `search_text`. |
| `app/data/avatar_rules.json` | JSON object | small | Per-avatar display name, card type, CMC prompt. |
| `images_dithered/<type>/<cmc>/<name>.bmp` | 1-bit BMP, 384 px wide | ~25 KB each, 32,981 files | Filename = card name stripped of `/ " '`. **This filename convention is the de-facto primary key** joining the index to images. |
| `images/<type>/<cmc>/<name>.jpg` | JPG | ~180 KB each | Desktop-only staging; the app falls back to these locally but they are never deployed. |
| `images_dithered/token/<scryfall-id>.bmp` | 1-bit BMP | — | Tokens are keyed by Scryfall card id instead of name. |
| `deck_lists/<format>/<file>.txt` + `index.json` | plain text | 140 KB | Produced by `fetch_top8_decklists.py`. |

Card types supported: creature, instant, sorcery, artifact, enchantment,
land, planeswalker, battle. The UI only shows types that have images on disk.

## 5. Frontend

- Entry: `js/main.js` (since removed) imports 10 modules and instantiates `Mo`
  on DOMContentLoaded. Modules: core, ui-helpers, momir, stonehewer, jhoira,
  tokens, card-search, decklist, top8, stats (~1.1k lines total).
- Each feature is a "window" snippet in `app/templates/snippets/` paired with
  a JS module; the UI is a single page of draggable-style windows.
- Build: `npm run build` (sass + esbuild). Dev: `npm run dev:live` runs
  Flask + sass watch + esbuild watch + BrowserSync proxy on port 3000.
- Built artefacts (`app/static/js/mo.min.js`, `app/static/css/style.css`) are
  committed to Git and rsynced to the Pi as-is; the Pi has no Node.
- Cache busting is a random query param per page load in `index.html`.

## 6. Deployment and operation

- `source config.sh && scripts/deploy/deploy_pi.sh` rsyncs the project to
  `~/Mo` on the Pi (tries `mo.local`, `10.42.0.1`, `192.168.4.1`), then
  restarts the `momir` systemd service.
- rsync **excludes** `momir_env`, `node_modules`, `/images`, `/cards_json`,
  `raw_cards`, `AtomicCards.json`, `.git`. It runs with `--delete`.
- The Pi therefore holds only the app + `images_dithered/` + `app/data/` +
  `deck_lists/` — **about 1 GB of library data, not 7.5 GB** (the v2 plan's
  7.5 GB figure describes the desktop working set: 5.8 GB `images/`,
  910 MB `images_dithered/`, 174 MB `cards_json/`).
- systemd units: `momir.service` (Flask) and `momir-netswitch.service`
  (GPIO WiFi-mode selection at boot). nginx proxies port 80 → Flask.
- Dev server runs via `run.sh` on port 8000 with `--debug`.

## 7. Printing path

`print_image()` in [printer.py](../app/printer.py):

1. Opens image with Pillow, converts to 1-bit, resizes to 384 dots wide
   (NEAREST) if needed.
2. Emits ESC/POS `GS v 0` raster command + row data.
3. Writes raw bytes to `/dev/usb/lp0` (plain file write) or a serial device
   via pyserial (9600 baud default, `MOMIR_PRINTER_*` env overrides).
4. Double-sided cards are printed as one pre-stacked image (two faces merged
   vertically at build time), so "continuous printing" needs no special
   printer logic.
5. Momir prints append sanitised ASCII rules text after the image.

Any v2 frontend work must not change: 384-dot width assumption, the dithered
BMP preference order (`images_dithered` first), card ordering in decklist
prints, or the stacked-DFC convention.

## 8. Gaps relevant to v2 (observed, not yet fixed)

- **No tests** of any kind in the repository.
- **No auth** on any endpoint (blocker for Mo Admin actions).
- **No job model**: printing and (future) imports have no status, logs,
  retry, or persistence; threads die silently with the process.
- Built frontend artefacts committed to Git (v2's Vite build should decide
  this deliberately: commit `dist/` vs. build during deploy).
- `index.html` hardcodes `lang="nl"` and random-per-load cache busting.
- Image lookups do repeated directory scans per request
  (`find_card_image_stem` iterates a CMC folder per result); fine today
  because result sets are capped at 12.
- The card-name → filename sanitisation rule is duplicated in at least four
  places (app helpers, utils, add_cards, pipeline) and is the implicit join
  key of the whole library — a prime candidate for a single shared module
  in Phase 3.
