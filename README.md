# Argus — Victoria 3 Weekly Export Mod

Argus is a Victoria 3 mod and companion script that exports weekly game-state data to a JSON file, so you can hand it to an AI assistant (like Claude) for strategic analysis during a playthrough.

## What it exports

Every in-game week, Argus records:

- **Date** — current in-game date
- **Population** — total population of your nation
- **GDP** — total GDP and GDP per capita
- **Diplomatic relations** — alliances, defensive pacts, and subjects
- **Protectorate candidates** — small independent nations you could absorb
- **Subject liberation candidates** — nations under other powers you could free

Records are appended to a single JSON file, so you can track trends over time (alliance shifts, economic growth, diplomatic changes across decades).

## Requirements

- Victoria 3 (Steam)
- Python 3.11+
- Steam launch options: `-debug_mode -filewatcher`

## Setup

### 1. Install the mod

Run the deploy script to copy the mod into your Victoria 3 mod folder and re-encode files with the UTF-8 BOM the game requires:

```powershell
powershell -ExecutionPolicy Bypass -File deploy.ps1
```

> **Note:** `deploy.ps1` has hardcoded paths for the source and destination. Edit the `$source` and `$dest` variables at the top of the file to match your system.

Then enable the mod in the Victoria 3 launcher.

### 2. Add Steam launch options

Right-click Victoria 3 in Steam → Properties → Launch Options:

```
-debug_mode -filewatcher
```

### 3. Run the companion script

Before (or after) launching the game, start the watcher:

```bash
cd companion
python tail_log.py
```

It will watch Victoria 3's `debug.log` for Argus output lines, parse them, and append each weekly record to:

```
Documents/Paradox Interactive/Victoria 3/mod_export/argus_data.json
```

> **Note:** `tail_log.py` also has a hardcoded path to the Victoria 3 documents folder. Edit the `DOCUMENTS` variable near the top of the file to match your system.

Press `Ctrl+C` to stop the watcher.

## Output format

```json
[
  {
    "date": "January 1836",
    "player_country": "Great Britain",
    "player_tag": "GBR",
    "population": 12000000,
    "gdp": 450000000.0,
    "gdp_per_capita": 37.5,
    "diplomatic_relations": {
      "alliances": [{ "country": "France", "tag": "FRA" }],
      "defensive_pacts": [],
      "subjects": [{ "country": "British Raj", "tag": "RAJ" }],
      "other_agreements": []
    },
    "protectorate_candidates": [
      { "country": "Modena", "tag": "MOD", "reason": "Small independent nation on border with no GP patron" }
    ],
    "subject_liberation_candidates": [
      {
        "country": "Lombardy",
        "tag": "LOM",
        "current_overlord": "Austria",
        "tag_overlord": "AUS",
        "reason": "Subject of neighbouring power; player may have liberation CB"
      }
    ]
  }
]
```

## Project structure

```
mod/                        Victoria 3 mod files
  common/journal_entries/   Weekly pulse trigger (journal entry)
  common/on_actions/        Placeholder (not used)
  events/                   Debug log output events
  localization/english/     Localisation strings
companion/
  tail_log.py               Log watcher and JSON writer
  schema.py                 Data schema / dataclasses
deploy.ps1                  Copies mod to game folder with UTF-8 BOM encoding
vic3_argus.mod              Mod descriptor for the launcher
```

## How it works

Victoria 3's scripting layer has no direct file I/O, so Argus uses the game's `debug_log` effect (available in `-debug_mode`) to write tagged lines to `debug.log`. The companion script watches this file, parses the tagged lines, and writes structured JSON.

## Licence

MIT
