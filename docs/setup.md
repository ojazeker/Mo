# Initial Setup

This guide covers a fresh Pi and the optional desktop full-library build.
For routine set additions, use Mo Admin on the Pi instead of rebuilding the
library. The desktop Python pipeline runs on **Mac, Linux, or Windows**;
shell scripts require Mac/Linux or [WSL](https://learn.microsoft.com/en-us/windows/wsl/).

---

## 1. Flash the Raspberry Pi

Download and install [Raspberry Pi Imager](https://www.raspberrypi.com/software/).

- **OS:** Raspberry Pi OS Lite (32-bit) — no desktop needed
- **Storage:** your SD card

Before writing, click the **gear icon** (or "Edit Settings") to pre-configure:

| Setting | Value |
|---|---|
| Hostname | `mo` |
| SSH | Enable (password auth) |
| Username | your choice (e.g. `pi`) |
| Password | your choice |
| WiFi | your home network (recommended for initial headless setup) |

Write the image, insert the SD card into the Pi, and power it on. Allow a few
minutes on first boot. With home Wi-Fi configured and your computer on the
same network, it should become reachable at `mo.local`. A fresh OS image does
not yet have Mo's hotspot configured.

## 2. Install Mo on the Pi (recommended)

Follow [One-time Pi Setup](deploy.md#one-time-pi-setup) to clone the project,
create the Pi's Python environment, install services and set the admin
password. Open `http://mo.local/admin`, log in, select a set and click Import.
The Pi downloads and dithers it; no AtomicCards download or Node installation
is needed on the Pi.

The remaining sections describe an **optional desktop setup and full-library
build**. Skip them if you only want to import individual sets through Admin.
Full rebuilds can exceed the Pi's RAM and should stay on a desktop.

---

## 3. Clone and create the desktop Python environment

```bash
git clone https://github.com/ojazeker/Mo.git
cd Mo

python3 -m venv momir_env

# Mac/Linux:
source momir_env/bin/activate
# Windows:
# momir_env\Scripts\activate

pip install -r requirements.txt
```

---

### Install frontend dependencies

```bash
npm ci --prefix frontend
npm run build
```

This type-checks and builds the Vue app and Sass into `app/static/v2/`.
Flask serves it at `/`, with Mo Admin at `/admin`.

---

## 4. Download AtomicCards.json

This is the master card database from [MTGJSON](https://mtgjson.com/downloads/all-files/),
used for desktop full-library builds. Incremental Admin imports use smaller
per-set files instead.

Download **AtomicCards.json** and place it at:

```
cards_json/AtomicCards.json
```

It's about 150MB and gitignored — you only need to re-download it when you want the latest card data.

---

## 5. Fetch the set list

This downloads release dates for all sets, used to pick the oldest printing of each card.

```bash
python3 scripts/build/fetch_set_list.py
```

Writes `cards_json/SetList.json`. Only needs re-running when new sets release.

---

## 6. Extract card data

This reads `AtomicCards.json` and produces a smaller JSON per card type containing only the cards the app needs.

```bash
python3 scripts/build/extract_cards.py --type all
```

This takes ~5 minutes. It writes files like `cards_json/creatures_for_download.json`, `cards_json/instants_for_download.json`, etc.

To do just one type (e.g. creatures only, which is needed for Momir Basic):

```bash
python3 scripts/build/extract_cards.py --type creature
```

---

## 7. Download images from Scryfall

Using the JSON files from step 6, this fetches card images from Scryfall,
preferring the oldest eligible paper printing when available.
This will take a while and you should be seeing what images its trying to pull. Grab a coffee and wait.

```bash
python3 scripts/build/download_images.py --type all
```

Or one type at a time:

```bash
python3 scripts/build/download_images.py --type creature    # ~17k images, ~30 min
python3 scripts/build/download_images.py --type instant     # ~3.5k images, ~5 min
```

Images land in `images/{type}/<cmc>/`. The app only shows card types that have images on disk, so you can start with just creatures if you want.

---

## 8. Dither images for thermal printing

The thermal printer needs monochrome BMP files. This converts the downloaded JPGs using Floyd-Steinberg dithering.

```bash
python3 scripts/build/dither_for_printer.py images/creature/ images_dithered/creature/

# Or all types at once:
for type in creature instant sorcery artifact enchantment land planeswalker battle; do
  python3 scripts/build/dither_for_printer.py images/$type/ images_dithered/$type/
done
```

---

## 9. Build the card text index

AtomicCards.json is too large to load directly on the Pi. This desktop step
builds a compact index for card text and search (roughly 10 MB in the audited
library, rather than the full upstream database).

It's used by the in-app card search:

```bash
python3 scripts/build/build_card_text_index.py
```

Writes `app/data/card_text_index.json`.

---

## 10. Run the app locally

```bash
# Mac/Linux:
source momir_env/bin/activate
./run.sh

# Windows (WSL or Git Bash):
source momir_env/bin/activate
bash run.sh
```

For live reloading, keep Flask running and start Vite in another terminal:

```bash
npm run dev
```

- Open `http://127.0.0.1:8000` (or `http://127.0.0.1:5173` with Vite).
- Try to get a random momir card.
- You should see `✓ Loaded compact card text index` in the terminal output.

---

## Tokens and avatars

```bash
python3 scripts/build/download_tokens.py
python3 scripts/build/dither_tokens.py
python3 scripts/build/refresh_token_metadata.py
```

For the avatar images, create folder `images/avatars/` and place avatars you wish to use named: `jhoira_avatar.jpg`, `momir_avatar.jpg` and `stonehewer_avatar.jpg`.
I created my own avatars because I did not like the default ones.

```bash
python3 scripts/build/dither_avatars.py
```

---

## Next steps

- [develop.md](develop.md) — working on the frontend and Flask app
- [update.md](update.md) — adding new sets, re-running parts of the pipeline
- [deploy.md](deploy.md) — getting it all running on the Pi

Publishing a desktop-built library requires `--publish-library`; normal
deployments deliberately leave the Pi's library untouched. Back up the Pi
before replacing a library that contains Pi-side imports.
