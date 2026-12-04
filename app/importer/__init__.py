"""Mo set-import pipeline (v2, Phase 3).

Pi-runnable, incremental, recoverable imports of MTGJSON sets:

- `naming`     — the single source of truth for card-name → filename rules
- `extract`    — card classification and index-entry extraction from set JSON
- `mtgjson`    — fetching/caching SetList and per-set files from MTGJSON
- `scryfall`   — batched image lookups and downloads
- `dither`     — Floyd-Steinberg thermal dithering (shared with scripts/build)
- `index`      — incremental, atomic card_text_index.json updates
- `state`      — per-set library state (what is installed, when, outcome)
- `jobs`       — persistent single-slot job records and logs
- `set_import` — the orchestrator: stage → validate → publish
- `cli`        — `python -m app.importer.cli` entry points

Runtime state (jobs, staging, library state, cached set JSON) lives in
`<repo>/data/`, which is never committed and never touched by deploys.
"""
