"""City filter on free-text locations.

Milano matches if any location string contains:
  - the word "Milano" or "Milan" (any case, accents ignored), or
  - an Italian postcode 201xx (20100-20199, the city of Milan),
but not "Milano Marittima" (a seaside town near Ravenna).
"Milanese" and "Milanofiori" do not match, because words must match whole.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable


def _fold(text: str) -> str:
    """Lowercase and strip accents: 'Milán' -> 'milan'."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).casefold()


@dataclass(frozen=True)
class CityRule:
    aliases: tuple[str, ...]
    postcode: re.Pattern[str] | None = None
    exclude: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        names = "|".join(re.escape(_fold(a)) for a in self.aliases)
        object.__setattr__(self, "_name_re", re.compile(rf"\b(?:{names})\b"))
        excl = [re.compile(rf"\b{re.escape(_fold(e))}\b") for e in self.exclude]
        object.__setattr__(self, "_exclude_re", excl)

    def matches(self, text: str | None) -> bool:
        if not text:
            return False
        folded = _fold(text)
        for ex in self._exclude_re:  # type: ignore[attr-defined]
            folded = ex.sub(" ", folded)
        if self._name_re.search(folded):  # type: ignore[attr-defined]
            return True
        return bool(self.postcode and self.postcode.search(folded))


CITIES: dict[str, CityRule] = {
    "milano": CityRule(
        aliases=("milano", "milan"),
        postcode=re.compile(r"(?<!\d)201\d{2}(?!\d)"),
        exclude=("milano marittima",),
    ),
}


def get_city(city: str) -> CityRule:
    try:
        return CITIES[_fold(city)]
    except KeyError:
        raise ValueError(f"unknown city {city!r}; known: {sorted(CITIES)}") from None


def matches_city(locations: Iterable[str | None], city: str) -> bool:
    rule = get_city(city)
    return any(rule.matches(loc) for loc in locations)
