# Mo Import Pipeline and Admin

The `app/importer/` package makes set imports incremental, idempotent,
recoverable and observable, and runs on the Pi itself using per-set payloads
instead of the full AtomicCards database. See
[v2-import-workflow.md](v2-import-workflow.md) for the original measurements
and estimates; they are not a measured peak-memory guarantee for every set.
The desktop scripts in
`scripts/build/` remain the full-rebuild / recovery path.

## Usage (CLI)

On the machine whose library you want to modify, start in the repo root:

```bash
cd ~/Mo  # adjust if your checkout is elsewhere
source momir_env/bin/activate
```

Then:

```bash
python3 -m app.importer.cli list-sets            # recent paper sets + installed status
python3 -m app.importer.cli import-set SOS       # import or update one set
python3 -m app.importer.cli import-set SOS --keep-raw   # also keep JPGs (desktop)
python3 -m app.importer.cli jobs                 # job history with outcomes
python3 -m app.importer.cli log <job-id>         # full log of one job
python3 -m app.importer.cli validate             # every index entry has an image?
python3 -m app.importer.cli set-admin-password   # set the Mo Admin password
```

`import-set` is safe to retry: completed work is skipped, failures are retried,
and entries are deduplicated. Only one import can run at a time; don't run
desktop full-rebuild tools or replace library files concurrently.

## Mo Admin (browser)

The same pipeline is exposed at **`/admin`**: library overview
with installed sets, the MTGJSON set list with Import/Update actions, live
job status with logs, retry for failed/interrupted jobs, and a validation
check. Login and session-status endpoints are public; library and Wi-Fi
operations require an admin session. Set the password once with
`set-admin-password` (stored as a salted pbkdf2 hash in
`data/admin_auth.json`; sessions use a signed cookie keyed by
`data/flask_secret_key`). One import job runs at a time.

Opening Admin on a phone or laptop does not run the import there: the Flask
server at `mo.local` does the work on the Pi. Internet is required for new set
downloads and imagery, not for printing existing cards. A cached set list can
still appear while offline.

The **Imported sets** list records imports made through this importer, not
every set represented in an older desktop-built library. Search cards in
Card Print by card name, not set code.

## What Import and Update currently mean

Both buttons run the same incremental task. Existing card images and indexed
names are skipped; missing cards/images are added or repaired. This is not a
full upstream synchronisation: it does not refresh existing rules text,
replace changed artwork, or automatically discover changes to a cached set.

The set list is refreshed at most daily, with stale-cache fallback offline.
Per-set JSON under `data/sets/` is reused without an expiry. To fetch a newer
payload for a set that changed upstream, wait until no import is running,
remove only that set's cached file (for example `data/sets/SOS.json`), then
import it again. Existing assets still remain unchanged. Back up before any
intentional library replacement.

## How an import works

Card Print and token search automatically reload changed library indexes on the
next request after an import. No app restart is required.

1. **Fetch** the per-set MTGJSON file (`https://mtgjson.com/api/v5/<CODE>.json`,
   cached in `data/sets/`). Funny/alchemy sets are refused.
2. **Plan** incrementally: a card needs work if its name (per card type) is
   missing from `card_text_index.json` or its dithered BMP is missing. This
   also repairs the old "downloaded but never dithered" edge case.
3. **Stage**: images are downloaded from Scryfall (batched by `oracle_id`,
   DFC faces stacked), dithered to 384 px 1-bit BMPs and written under
   `data/staging/<SET>/` — never directly into the live library.
4. **Tokens**: new tokens from the set's `tokenSetCode` (deduped by
   `oracle_id`, filtered to genuine token/emblem printings) are staged with
   the same dithering settings. Double-faced token imports currently use
   the first available face; ordinary double-faced cards are stacked.
   Sets without a token set import no tokens — unlike the old
   `add_cards.py`, which fell back to the set's own code and could import
   regular cards as tokens.
5. **Validate**: every staged image must exist and parse as an image.
   Resumed staged images are checked too; corrupt files are downloaded again.
   Index entries for failed cards are withheld so the index never points at
   a missing image. Validation failure aborts before publishing.
6. **Publish**: staged BMPs move into `images_dithered/`, index entries and
   token metadata are appended via atomic writes (temp file + rename), the
   per-set outcome is recorded in `data/library_state.json`, staging is
   cleared. Publishing is incremental, not a single transaction: interruption
   can leave extra images or a partially published set. Retry to finish; image
   and metadata writes are atomic and retry skips completed work.

## State and observability

Importer state and caches live in `data/` (gitignored, excluded from deploys).
The live library remains in `app/data/` and `images_dithered/`:

| Path | Contents |
|---|---|
| `data/jobs/<id>.json` + `.log` | One record + log per import job; survives restarts. A job left queued or running by a dead process shows as `interrupted`. Each log rotates at 1 MiB, retaining two older files. |
| `data/library_state.json` | Per-set: name, release date, MTGJSON version, import date, summary counts. |
| `data/staging/<SET>/` | In-flight images; removed after publish. |
| `data/sets/`, `data/SetList.json` | Cached MTGJSON downloads. |

Only one job runs at a time across CLI and web processes, using a local file
lock. Retrying a failed or interrupted import is simply running
`import-set <CODE>` again. Partial card or token failures mark the job failed,
with the summary retained for review. Job records accumulate over time; archive
or remove old completed records and their logs manually if storage is limited.
Service logs are managed separately by systemd's journal.
The app does not set a journal size limit; journal retention depends on the
Pi's system configuration. `journalctl --disk-usage` shows its current usage.

## Identifiers

| Entity | Identifier |
|---|---|
| Set | MTGJSON set `code` (and `tokenSetCode` for its tokens) |
| Card ↔ Scryfall | `scryfallOracleId` (name fallback) |
| Card ↔ image file | sanitised name + card type + int CMC (see `app/importer/naming.py`, the single source of truth for these rules) |
| Token | Scryfall card `id` (files) / `oracle_id` (dedupe) |

## Deployment interaction

Pi-side imports modify `images_dithered/` and `app/data/` on the Pi. A
normal Mac deploy now protects these files:

```bash
source config.sh && scripts/deploy/deploy_pi.sh
```

which leaves `images_dithered/`, `app/data/` and `deck_lists/` untouched.
`data/` (jobs, staging, state) is always excluded. Use `--publish-library`
only for an intentional full desktop-library publish, after a backup.
See [deployment and recovery](deploy.md#backup-restore-and-recovery).

## Notes

- The library validation command checks card-index image presence, not a
  complete token/image-integrity audit or a full index rebuild. It is stricter
  than runtime lookup (which also matches case-insensitively); it checks exact
  stems plus the front face of DFC names. The original library had roughly
  970 missing-image reports; re-import affected sets to repair missing cards.
- Tests: `python3 -m unittest discover tests` (no network needed).
