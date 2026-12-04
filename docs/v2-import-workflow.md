# Mo v2 — Import Workflow Trace & Measurements (Phase 0)

**Historical Phase 0 audit**, not current operating instructions. The legacy
workflow and commands below describe the pre-v2 baseline. Routine imports now
run on the Pi through [Mo Admin](v2-importer.md); normal deploys preserve the
Pi library, and intentional desktop library publishing requires
`--publish-library`. See [deploy.md](deploy.md).

How a new MTG set got from upstream data to printable cards at audit time, what the
pipeline already does well, where it falls short of the v2 requirements, and
where imports should run. Companion to
[v2-current-state.md](v2-current-state.md).

## 1. The two pipelines

### 1a. Full library build (first-time / rebuild, desktop only)

Documented in [update.md](update.md). All steps run on the Mac inside
`momir_env`:

1. `fetch_set_list.py` → `cards_json/SetList.json` (set release dates, used
   to exclude funny/alchemy sets and pick first printings).
2. `extract_cards.py --type <type|all>` reads `cards_json/AtomicCards.json`
   (146 MB, streamed with **ijson**) → `<type>s_for_download.json` per type.
3. `download_images.py --type <type|all>` downloads from the Scryfall
   `/cards/collection` API (batches of 70, throttled) →
   `images/<type>/<cmc>/<name>.jpg`. Double-faced cards are stacked into one
   JPG. ~30 min for ~17k creatures.
4. `dither_for_printer.py` → Floyd–Steinberg 1-bit BMPs at 384 px wide with
   auto-brightness → `images_dithered/<type>/<cmc>/<name>.bmp`.
5. `build_card_text_index.py` reads **every** JSON in `cards_json/`
   (including AtomicCards.json via plain `json.load`) →
   `app/data/card_text_index.json`.
6. Tokens separately: `download_tokens.py` → `dither_tokens.py` →
   `refresh_token_metadata.py` → `app/data/token_data.json`.

### 1b. Incremental set add (the common case)

One command: `add_cards.py cards_json/additional_sets/<SET>.json`
([add_cards.py](../scripts/build/add_cards.py)). Steps per card type:

1. **Extract** — parse the per-set MTGJSON file; keep paper-legal,
   non-funny, non-`A-` cards; skip any card whose normalised name is already
   in `card_text_index.json` for that type **or** whose JPG already exists
   on disk.
2. **Download** — Scryfall `/cards/collection` by `scryfallOracleId`
   (name fallback), 70/batch, 0.1 s between batches; DFCs stacked.
3. **Dither** — same Floyd–Steinberg + brightness lift, straight to
   `images_dithered/`.
4. **Tokens (3b)** — query Scryfall for the set's `tokenSetCode`; add only
   tokens whose `oracle_id` is not yet in `token_data.json`; download +
   dither + append metadata.
5. **Rebuild index** — shells out to `build_card_text_index.py`, which
   re-reads all of `cards_json/` including AtomicCards.json.

Then: `source config.sh && scripts/deploy/deploy_pi.sh` rsyncs the app +
`images_dithered/` + `app/data/` to the Pi and restarts the service.
`images/` and `cards_json/` never leave the desktop.

## 2. Identifiers and state (what "incremental" keys on today)

| Entity | Stable id used | State store |
|---|---|---|
| Card (gameplay object) | `scryfallOracleId` for Scryfall lookups; **sanitised card name** (`/ " '` stripped) + type + CMC for everything on disk | Presence in `card_text_index.json` + file existence in `images/` / `images_dithered/` |
| Token | Scryfall card `id` (files), `oracle_id` (dedupe) | `app/data/token_data.json` |
| Set | MTGJSON set `code` / `tokenSetCode` | Not tracked — nothing records which sets were imported, when, or with what outcome |
| Import run | — | Nothing persisted; progress and errors go to stdout only |

## 3. How the current pipeline scores against v2 requirements

| Requirement | Today | Gap |
|---|---|---|
| Incremental | ✅ Good — skips by index membership, file existence, token oracle_id | — |
| Idempotent | ✅ Mostly — re-running `add_cards.py` is safe; no duplicates | One edge case below |
| Recoverable | ⚠️ Partial | If download succeeds but dithering fails/interrupts, a re-run **skips the card** (JPG exists) yet the index rebuild still indexes it → card searchable on the Pi but with no deployable BMP (the JPG fallback only exists on the desktop). No retry pass exists for this state. |
| Observable | ❌ | Console output only; no persisted log, status, or summary |
| Validated / safe publish | ❌ | No check that every indexed card has a dithered image before deploy; `rsync --delete` publishes whatever state the desktop is in, mid-import included |
| Set-level tracking | ❌ | No record of installed sets or available updates; "what's installed" cannot be answered today |

Other notes:

- The index rebuild is **all-or-nothing**: adding a 300-card set re-parses
  the full 146 MB AtomicCards.json. There is no per-set incremental index
  update.
- Upstream semantics: MTGJSON per-set files + `SetList.json` give stable set
  codes and release dates; Scryfall gives stable `oracle_id`/card `id` and
  reliable image URIs. Nothing signals "images changed upstream", so
  re-download decisions can only key on local file absence — acceptable.

## 4. Measurements (December 2026, M-series Mac, this repository)

| Metric | Value |
|---|---|
| Library size (desktop) | `images/` 5.8 GB (32,981 JPGs, ~180 KB avg) · `images_dithered/` 910 MB (32,981 BMPs, ~25 KB avg) · `cards_json/` 174 MB |
| Library size (Pi) | ~1 GB (`images_dithered/` + `app/data/` + decklists) |
| Card index | 32,812 entries, ~10 MB JSON |
| Dithering speed | 19 ms/image on Mac (30-image sample). CPU-bound; expect roughly 10–20× slower per core on the Pi Zero 2 W → ~0.2–0.4 s/image |
| Index rebuild memory | **1.25 GB peak RSS** just to `json.load` AtomicCards.json (measured) — before building the index on top |
| Per-set input | 0.7–4.2 MB MTGJSON file (HOC/HOB/MSH/SOS/MSC on hand) |
| Per-set download | Network-bound: full-library numbers in update.md (~17k images / ~30 min) imply ~0.1 s/image; a ~300-card set ≈ 2–5 min including Scryfall throttling |
| Pi storage headroom needed per set | ~300 dithered BMPs ≈ 8 MB (plus ~55 MB JPG staging only if raw images are kept) |

Representative set-import profile (one ~300-card set, extrapolated from the
measured components):

| Stage | Desktop | Pi Zero 2 W (estimated) |
|---|---|---|
| Parse set JSON | < 1 s, < 50 MB RAM | a few seconds, < 50 MB RAM |
| Download images | 2–5 min (network-bound) | 2–6 min (network-bound, same) |
| Dither | ~6 s | ~1–2 min |
| Token pass | < 1 min | 1–2 min |
| Index rebuild | ~1 min, **> 1.5 GB RAM** | **impossible as written** (512 MB total) |

## 5. Recommendation: where imports run

**Hybrid, with a small refactor — per-set imports on the Pi, full rebuilds on
the desktop.**

The measurements show exactly one hard blocker for Pi-side imports: the index
rebuild step, because it re-parses AtomicCards.json with `json.load`
(1.25 GB+ peak vs. 512 MB total RAM). Every other per-set stage is
comfortably within the Pi's capacity: inputs are a few MB, downloads are
network-bound, dithering is ~1–2 minutes per set, and storage growth is
~8 MB per set.

Therefore, for Phase 3:

1. **Make the index update incremental**: append/merge the new set's entries
   into `card_text_index.json` directly from the per-set JSON (the same
   filtering logic already exists in `add_cards.py`), instead of rebuilding
   from AtomicCards.json. AtomicCards then no longer needs to exist on the
   machine doing routine imports.
2. **Make raw-JPG staging optional** on the Pi (dither in-memory or delete
   the JPG after dithering) so per-set imports cost ~8 MB, not ~65 MB.
3. **Keep full-library rebuilds on the desktop** (they need AtomicCards.json
   and hours of downloads) with the existing rsync publish. This stays the
   documented recovery path.
4. One import job at a time on the Pi, staged outside the live library until
   validated — per the plan's job/publish requirements.

This is the only option that lets Mo Admin deliver its core promise (add a
set from the browser without SSH or the Mac being awake) without building a
distributed system. The fallback, if Pi-side imports prove unreliable in
practice, is option 2 from the plan (desktop runs imports, publishes to the
Pi) — the current workflow formalised — at the cost of Mo Admin only being
able to *request* imports, not run them.

## 6. Fix-first list for Phase 3 (from this trace)

1. Single shared module for name sanitisation / path resolution (currently
   duplicated in ≥ 4 files; it is the library's de-facto primary key).
2. Incremental index update (removes the AtomicCards dependency and the
   1.25 GB memory wall).
3. Persist per-set import state: set code, source version, date, counts
   (added/updated/skipped/failed), stage reached — the data Mo Admin's
   library overview needs.
4. Validation pass: every indexed card has a dithered BMP; retry pass for
   the downloaded-but-not-dithered edge case.
5. Stage imports in a working directory and publish atomically; never let
   `rsync --delete` or a crashed import leave the live library mixed-state.
