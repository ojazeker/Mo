# Mo

**Mo v2** — this is the v2 release, with a Vue web interface, on-device card
and token imports, and browser-based Wi-Fi setup.

![Mo](docs/images/mo.jpg)

Mo is a Raspberry Pi thermal printer solution for Magic: The Gathering.  
Get a random momir creature, print cards, decks, tokens, anything really! 
Browsing and printing work offline once the library is installed.

This started as a Momir Basic printer, but right now it has functionality way beyond that.


## Features

- Momir Basic, pick a CMC and Mo will print instantly
- Mo-Jho-Sto support, complete with avatar images
- System 7 inspired web interface with numpad and token/card search windows
- Decklist window to print multiple cards at once, deck-preview window to review before print
- MTGTOP8 scraper to pull top 8 decks in various formats
- Offline browsing and printing — images and databases are stored on the Pi; importing sets needs internet
- Dithered images optimised for thermal printing
- Switch for hotspot/network mode (handy when away from home)
- Desktop library tools prefer first printings; incremental imports reuse existing card images
- Webapp support for bookmarking without an adress bar on mobile devices
- Double-sided cards get printed as one continuous image
- Vue frontend at `http://mo.local/`, with set imports and Wi-Fi setup at `/admin`

Use the **Admin** button at the bottom of the main page to open settings,
including when Mo is saved to an iOS Home Screen without an address bar.
After login, a small Internet indicator checks whether the Pi can reach MTGJSON.
Click it to recheck; an unreachable result can also mean MTGJSON is temporarily unavailable.
Admin also has a **Text Print** box for addresses or other plain text (up to
2000 characters). Line breaks are preserved; printing works offline using the
printer's built-in font. Accented characters depend on the printer's character support.
Select **Landscape / large text** to print a larger font rotated 90 degrees along
the paper. Landscape labels must fit across the paper; reduce the number of
lines if Mo reports that the label is too tall. An extra 100 blank printer pixels
before and after the rotated image give the label longer ends.

## How it works

The project has two maintenance workflows:

**Routine imports (on the Pi)** — open `http://mo.local/admin`, select a set,
and the Pi downloads, dithers, validates and adds the cards and tokens. Connect
the Pi to home Wi-Fi for downloads; afterward, browsing and printing work in
hotspot mode without internet.

**Development and full rebuilds (on your Mac/PC)** — build the Vue frontend or
rebuild a complete library with the desktop tools. Normal deployments preserve
the Pi's library; `--publish-library` explicitly replaces it.

## Project Structure

```
Mo/
├── app/                          # Everything that runs on the Pi
│   ├── app.py                    # Flask app entry point
│   ├── utils.py                  # Card loading/filtering
│   ├── helpers.py                # Shared helpers
│   ├── printer.py                # ESC/POS thermal printer driver
│   ├── netswitch.py              # GPIO switch reader — called by systemd at boot
│   ├── importer/                 # Incremental imports, validation and persistent jobs
│   ├── data/                     # Built by pipeline (gitignored)
│   │   ├── card_text_index.json
│   │   └── token_data.json
│   ├── routes/                   # Flask route blueprints
│   └── static/                   # Built Vue frontend and shared assets
├── images/                       # Downloaded full-colour images (gitignored)
│   ├── creature/
│   ├── instant/
│   ├── artifact/
│   ├── token/
│   └── ...                       # One folder per card type, subfolder per CMC
├── images_dithered/              # Dithered BMPs deployed to Pi (gitignored)
│   ├── creature/
│   ├── token/
│   └── ...
├── frontend/                     # Vue 3 + Vite + TypeScript frontend
├── sass/                         # Shared Sass styles bundled by Vite
├── cards_json/                   # MTGJSON source files (gitignored)
├── deck_lists/                   # Fetched decklists (gitignored)
├── data/                         # Import state, cache, jobs and admin credentials (gitignored)
├── scripts/
│   ├── build/                    # Mac/PC only — data pipeline
│   │   ├── pipeline.py           # Run all build steps
│   │   ├── extract_cards.py
│   │   ├── extract_creatures.py
│   │   ├── download_images.py
│   │   ├── download_tokens.py
│   │   ├── dither_for_printer.py
│   │   ├── dither_tokens.py
│   │   ├── dither_avatars.py
│   │   ├── dither_momir_avatar.py
│   │   ├── build_card_text_index.py
│   │   ├── refresh_token_metadata.py
│   │   ├── fetch_set_list.py
│   │   ├── fetch_top8_decklists.py
│   │   ├── add_cards.py
│   │   └── cleanup_images.py
│   └── deploy/                   # Pi setup and deployment
│       ├── deploy_pi.sh          # Mac → Pi rsync + service restart
│       ├── install_momir_service.sh  # Run once on Pi
│       └── switch_pi_network_mode.sh # Manual network mode switch
├── config.example.sh             # Copy to config.sh and fill in your values
├── docs/
│   ├── develop.md                # Local dev server, Sass, venv
│   ├── update.md                 # Adding cards, running the build pipeline
│   └── deploy.md                 # Pi setup, rsync, systemd, network modes
├── run.sh                        # Local dev start script
└── requirements.txt
```

## Docs

| Guide | Contents |
|---|---|
| [docs/setup.md](docs/setup.md) | First-time setup — environment, downloading data, building images |
| [docs/develop.md](docs/develop.md) | Local dev server, Sass, JS, API routes |
| [docs/update.md](docs/update.md) | Adding new sets, re-running parts of the pipeline |
| [docs/deploy.md](docs/deploy.md) | Pi setup, deploying updates, network modes |
| [docs/v2-importer.md](docs/v2-importer.md) | Admin login, set imports, retry and validation |
| [docs/bom.md](docs/bom.md) | Bill of materials — hardware components |
| [docs/hardware.md](docs/hardware.md) | Wiring, power setup, GPIO pinout |
| [docs/wishlist.md](docs/wishlist.md) | Features I'll probably add in the future |

## Support

I've done my best to make forking this project as easy as possible — it takes some work but it's a lot of fun to get printing this way!

If you enjoy the project, consider buying me a coffee:  
[ko-fi.com/ojazeker](https://ko-fi.com/ojazeker)