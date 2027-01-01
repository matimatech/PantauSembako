from dataclasses import dataclass

from pantausembako.ingestion.config import PROVINCES
from pantausembako.nlp.entities import (
    AMBIGUOUS_COMMODITIES,
    COMMODITIES,
    EXTRA_COMMODITY_ALIASES,
    EXTRA_PROVINCE_ALIASES,
    PERIOD_ALIASES,
    build_alias_map,
)
from pantausembako.nlp.intents import Intent

_COMMODITY_ALIASES = build_alias_map(
    COMMODITIES,
    key_field="slug",
    name_field="name",
    extra_aliases=EXTRA_COMMODITY_ALIASES,
)

_COMMODITY_LOOKUP: dict[str, str] = {}
for _slug, _aliases in _COMMODITY_ALIASES.items():
    for _alias in _aliases:
        _COMMODITY_LOOKUP[_alias] = _slug

_PROVINCE_ALIASES = build_alias_map(
    PROVINCES,
    key_field="code",
    name_field="name",
    extra_aliases=EXTRA_PROVINCE_ALIASES,
)

_PROVINCE_LOOKUP: dict[str, str] = {}
for _code, _aliases in _PROVINCE_ALIASES.items():
    for _alias in _aliases:
        _PROVINCE_LOOKUP[_alias] = _code

_PERIOD_LOOKUP: dict[str, int] = {}
for _days, _aliases in PERIOD_ALIASES.items():
    for _alias in _aliases:
        _PERIOD_LOOKUP[_alias] = _days

_SORTED_COMMODITY_ALIASES = sorted(_COMMODITY_LOOKUP, key=len, reverse=True)
_SORTED_PROVINCE_ALIASES = sorted(_PROVINCE_LOOKUP, key=len, reverse=True)
_SORTED_PERIOD_ALIASES = sorted(_PERIOD_LOOKUP, key=len, reverse=True)
_SORTED_AMBIGUOUS = sorted(AMBIGUOUS_COMMODITIES, key=len, reverse=True)


@dataclass
class ParseResult:
    intent: Intent
    commodity_slug: str | None = None
    province_code: str | None = None
    province_code2: str | None = None
    period_days: int | None = None
    message: str | None = None


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def extract_commodity(text: str) -> tuple[str | None, str | None]:
    normalized = _normalize(text)

    for alias in _SORTED_AMBIGUOUS:
        if alias in normalized:
            continue

    for alias in _SORTED_COMMODITY_ALIASES:
        if alias in normalized:
            return _COMMODITY_LOOKUP[alias], None

    for token in _SORTED_AMBIGUOUS:
        if token in normalized:
            candidates = AMBIGUOUS_COMMODITIES[token]
            from pantausembako.nlp.entities import COMMODITY_NAMES

            names = " atau ".join(
                COMMODITY_NAMES[c] for c in candidates
            )
            return None, f"Maksud lo bahan {names}? Tulis lebih spesifik ya."

    return None, None


def extract_provinces(text: str) -> list[str]:
    normalized = _normalize(text)
    matches: list[tuple[int, str]] = []

    for alias, code in _PROVINCE_LOOKUP.items():
        pos = normalized.find(alias)
        if pos != -1:
            matches.append((pos, code))

    matches.sort(key=lambda m: m[0])

    found: list[str] = []
    for _, code in matches:
        if code not in found:
            found.append(code)

    return found


def extract_period(text: str) -> int | None:
    normalized = _normalize(text)

    for alias in _SORTED_PERIOD_ALIASES:
        if alias in normalized:
            return _PERIOD_LOOKUP[alias]

    return None
