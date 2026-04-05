#!/usr/bin/env python3
"""
Argus — Victoria 3 Weekly Export Companion Script

Watches the Victoria 3 debug.log file for lines emitted by the Argus mod,
parses them into structured records, and appends each weekly record to a JSON
file that can be given to Claude for analysis.

Usage:
    python tail_log.py

Press Ctrl+C to stop.

Log format (one record per in-game week)
─────────────────────────────────────────
  ARGUS_BEGIN|<date>|<player_name>|<player_tag>
  ARGUS_POP|<population>       (game fmt: "v; 12345678!")
  ARGUS_GDP|<gdp>              (game fmt: "v; 450000000!")
  ARGUS_ALLY|<name>|<tag>       (one line per ally)
  ARGUS_VASSAL|<name>|<tag>     (one line per subject)
  ARGUS_PROT_CAND|<name>|<tag>  (one line per candidate)
  ARGUS_LIB_CAND|<name>|<tag>   (immediately followed by…)
  ARGUS_LIB_OVERLORD|<name>|<tag>
  ARGUS_END
"""

import json
import re
import sys
import time
from pathlib import Path

from schema import (
    CountryRef,
    DiplomaticRelations,
    LiberationCandidate,
    ProtectorateCandidate,
    WeeklyRecord,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# Path.home() may resolve to the wrong drive on multi-drive Windows setups.
# Victoria 3 documents are on F: for this machine.
DOCUMENTS = Path("F:/Users/dave/Documents/Paradox Interactive/Victoria 3")
LOG_FILE = DOCUMENTS / "logs" / "debug.log"
OUTPUT_DIR = DOCUMENTS / "mod_export"
OUTPUT_FILE = OUTPUT_DIR / "argus_data.json"

# How long to wait (seconds) between log polls when no new data arrives.
POLL_INTERVAL = 0.5

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_int(raw: str) -> int:
    """Extract an integer from a game-formatted number string.

    Handles formats like '12500000', '12,500,000', 'v; 12500000!' etc.
    Returns 0 if no digits are found.
    """
    digits = re.sub(r"[^0-9]", "", raw)
    return int(digits) if digits else 0


def _parse_float(raw: str) -> float:
    """Extract a float from a game-formatted number string.

    Handles formats like '450000000', '450,000,000.00', 'v; 450000000.00!' etc.
    Returns 0.0 if no numeric content is found.
    """
    clean = re.sub(r"[^0-9.]", "", raw)
    try:
        return float(clean) if clean and clean != "." else 0.0
    except ValueError:
        return 0.0


# ---------------------------------------------------------------------------
# Parser state
# ---------------------------------------------------------------------------

class RecordBuilder:
    """Accumulates ARGUS_* lines into a single WeeklyRecord."""

    def __init__(self):
        self.reset()

    def reset(self):
        self._active = False
        self._date: str = ""
        self._player: str = ""
        self._tag: str = ""
        self._population: int = 0
        self._gdp: float = 0.0
        self._alliances: list[CountryRef] = []
        self._def_pacts: list[CountryRef] = []
        self._subjects: list[CountryRef] = []
        self._prot_cands: list[ProtectorateCandidate] = []
        self._lib_cands: list[LiberationCandidate] = []
        # Pending lib_cand waiting for its matching LIB_OVERLORD line.
        self._pending_lib_cand: LiberationCandidate | None = None

    def feed(self, line: str) -> "WeeklyRecord | None":
        """
        Feed one log line to the parser.
        Returns a completed WeeklyRecord when ARGUS_END is seen,
        otherwise returns None.
        """
        text = line.strip()
        idx = text.find("ARGUS_")
        if idx == -1:
            return None
        text = text[idx:]

        parts = text.split("|")
        tag = parts[0]

        if tag == "ARGUS_BEGIN":
            self.reset()
            self._active = True
            self._date = parts[1] if len(parts) > 1 else ""
            self._player = parts[2] if len(parts) > 2 else ""
            self._tag = parts[3] if len(parts) > 3 else ""

        elif not self._active:
            return None

        elif tag == "ARGUS_POP":
            self._population = _parse_int(parts[1]) if len(parts) > 1 else 0

        elif tag == "ARGUS_GDP":
            self._gdp = _parse_float(parts[1]) if len(parts) > 1 else 0.0

        elif tag == "ARGUS_ALLY":
            if len(parts) >= 3:
                self._alliances.append(CountryRef(country=parts[1], tag=parts[2]))

        elif tag == "ARGUS_DEFPACT":
            if len(parts) >= 3:
                self._def_pacts.append(CountryRef(country=parts[1], tag=parts[2]))

        elif tag == "ARGUS_VASSAL":
            if len(parts) >= 3:
                self._subjects.append(CountryRef(country=parts[1], tag=parts[2]))

        elif tag == "ARGUS_PROT_CAND":
            if len(parts) >= 3:
                self._prot_cands.append(ProtectorateCandidate(country=parts[1], tag=parts[2]))

        elif tag == "ARGUS_LIB_CAND":
            # Store candidate; wait for the next LIB_OVERLORD line to complete it.
            if len(parts) >= 3:
                self._pending_lib_cand = LiberationCandidate(
                    country=parts[1],
                    tag=parts[2],
                    current_overlord="",
                    tag_overlord="",
                )

        elif tag == "ARGUS_LIB_OVERLORD":
            # Complete the pending lib_cand with overlord data.
            if self._pending_lib_cand is not None and len(parts) >= 3:
                self._lib_cands.append(LiberationCandidate(
                    country=self._pending_lib_cand.country,
                    tag=self._pending_lib_cand.tag,
                    current_overlord=parts[1],
                    tag_overlord=parts[2],
                ))
                self._pending_lib_cand = None

        elif tag == "ARGUS_END":
            record = self._build()
            self.reset()
            return record

        return None

    def _build(self) -> WeeklyRecord:
        pop = self._population
        gdp = self._gdp
        gdp_per_capita = round(gdp / pop, 2) if pop > 0 else None

        return WeeklyRecord(
            date=self._date,
            player_country=self._player,
            player_tag=self._tag,
            population=pop,
            gdp=gdp,
            gdp_per_capita=gdp_per_capita,
            diplomatic_relations=DiplomaticRelations(
                alliances=self._alliances,
                defensive_pacts=self._def_pacts,
                subjects=self._subjects,
            ),
            protectorate_candidates=self._prot_cands,
            subject_liberation_candidates=self._lib_cands,
        )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def append_record(record: WeeklyRecord) -> None:
    """Append one weekly record to the output JSON array file."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    existing: list[dict] = []
    if OUTPUT_FILE.exists():
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
            if not isinstance(existing, list):
                existing = []
        except (json.JSONDecodeError, OSError):
            existing = []

    record_dict = record.to_dict()
    existing.append(record_dict)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    allies = record.diplomatic_relations.alliances
    ally_str = ", ".join(f"{a.country} ({a.tag})" for a in allies) if allies else "none"
    print(
        f"  [+] {record.date}  "
        f"{record.player_country} ({record.player_tag})  "
        f"pop={record.population:,}  gdp={record.gdp:,.0f}  "
        f"allies=[{ally_str}]"
    )


# ---------------------------------------------------------------------------
# Main tail loop
# ---------------------------------------------------------------------------

def tail(log_path: Path) -> None:
    print(f"Watching: {log_path}")
    print(f"Output:   {OUTPUT_FILE}")
    print("Press Ctrl+C to stop.\n")

    # Pre-load the set of already-recorded (date, tag) pairs from the existing JSON
    # so that reading from the beginning of debug.log is always safe — records that
    # were written in a previous session are skipped rather than duplicated.
    seen: set[tuple[str, str]] = set()
    if OUTPUT_FILE.exists():
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                for rec in json.load(f):
                    seen.add((rec.get("date", ""), rec.get("player_tag", "")))
            if seen:
                print(f"  [i] {len(seen)} record(s) already in JSON — will skip these.\n")
        except (json.JSONDecodeError, OSError):
            pass

    builder = RecordBuilder()

    # Read from the beginning of the file so that data written before this script
    # started is not missed. The seen-set above prevents re-writing old records.
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        last_pos = 0
        while True:
            line = f.readline()
            if not line:
                # Check for file truncation (e.g. if the log is manually cleared).
                # If the file is now smaller than our last read position, seek back
                # to the start so we don't miss new output.
                try:
                    current_size = log_path.stat().st_size
                except OSError:
                    current_size = last_pos  # can't stat; assume unchanged

                if current_size < last_pos:
                    print("  [i] debug.log was cleared — resuming from beginning.")
                    f.seek(0)
                    last_pos = 0
                    builder.reset()

                time.sleep(POLL_INTERVAL)
                continue

            last_pos = f.tell()
            record = builder.feed(line)
            if record is not None:
                key = (record.date, record.player_tag)
                if key in seen:
                    # Already in the JSON from a previous run — skip silently.
                    continue
                seen.add(key)
                append_record(record)


def main() -> None:
    if not LOG_FILE.exists():
        print(f"ERROR: Log file not found:\n  {LOG_FILE}", file=sys.stderr)
        print(
            "\nMake sure Victoria 3 is running (or has been run at least once)\n"
            "and that the path above is correct for your system.",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        tail(LOG_FILE)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
