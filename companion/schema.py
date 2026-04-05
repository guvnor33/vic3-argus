"""
Data schema for Victoria 3 Data Export Mod.

These dataclasses define the expected shape of each weekly record.
They are used by tail_log.py for validation before writing to JSON.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CountryRef:
    country: str   # Human-readable name, e.g. "France"
    tag: str       # 3-letter tag, e.g. "FRA"


@dataclass
class DiplomaticRelations:
    alliances: list[CountryRef] = field(default_factory=list)
    defensive_pacts: list[CountryRef] = field(default_factory=list)
    subjects: list[CountryRef] = field(default_factory=list)
    other_agreements: list[CountryRef] = field(default_factory=list)


@dataclass
class ProtectorateCandidate:
    country: str
    tag: str
    reason: str = "Small independent nation on border with no GP patron"


@dataclass
class LiberationCandidate:
    country: str
    tag: str
    current_overlord: str
    tag_overlord: str
    reason: str = "Subject of neighbouring power; player may have liberation CB"


@dataclass
class WeeklyRecord:
    date: str   # e.g. "January 1836" as returned by TimeKeeper.GetCurrentDate.GetString
    player_country: str
    player_tag: str
    population: int
    gdp: float
    gdp_per_capita: Optional[float]
    diplomatic_relations: DiplomaticRelations
    protectorate_candidates: list[ProtectorateCandidate]
    subject_liberation_candidates: list[LiberationCandidate]

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "player_country": self.player_country,
            "player_tag": self.player_tag,
            "population": self.population,
            "gdp": self.gdp,
            "gdp_per_capita": self.gdp_per_capita,
            "diplomatic_relations": {
                "alliances": [{"country": c.country, "tag": c.tag} for c in self.diplomatic_relations.alliances],
                "defensive_pacts": [{"country": c.country, "tag": c.tag} for c in self.diplomatic_relations.defensive_pacts],
                "subjects": [{"country": c.country, "tag": c.tag} for c in self.diplomatic_relations.subjects],
                "other_agreements": [{"country": c.country, "tag": c.tag} for c in self.diplomatic_relations.other_agreements],
            },
            "protectorate_candidates": [
                {"country": c.country, "tag": c.tag, "reason": c.reason}
                for c in self.protectorate_candidates
            ],
            "subject_liberation_candidates": [
                {
                    "country": c.country,
                    "tag": c.tag,
                    "current_overlord": c.current_overlord,
                    "tag_overlord": c.tag_overlord,
                    "reason": c.reason,
                }
                for c in self.subject_liberation_candidates
            ],
        }
