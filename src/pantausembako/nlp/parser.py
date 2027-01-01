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

    for alias in _SORTED_COMMODITY_ALIASES:
        if alias in normalized:
            return _COMMODITY_LOOKUP[alias], None

    for token in _SORTED_AMBIGUOUS:
        if token in normalized:
            candidates = AMBIGUOUS_COMMODITIES[token]
            from pantausembako.nlp.entities import COMMODITY_NAMES

            names = " atau ".join(COMMODITY_NAMES[c] for c in candidates)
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


_INTENT_KEYWORDS: list[tuple[Intent, tuple[str, ...]]] = [
    (Intent.CHEAPEST_PROVINCE, ("termurah", "paling murah", "paling murah")),
    (Intent.MOST_EXPENSIVE_PROVINCE, ("termahal", "paling mahal", "paling mahal")),
    (Intent.COMPARE_PROVINCES, ("banding", "vs", "dibanding", "bandingkan")),
    (
        Intent.PRICE_CHANGE,
        ("naik", "turun", "lonjakan", "melonjak", "perubahan", "ubah"),
    ),
    (Intent.SAVINGS, ("hemat", "untung", "grosir", "kulakan")),
    (Intent.LIST_PROVINCES, ("provinsi", "daerah", "wilayah", "area")),
    (Intent.HELP, ("bantu", "cara", "halo", "hai", "mulai")),
]


def _detect_intent(text: str, has_commodity: bool) -> Intent:
    for intent, keywords in _INTENT_KEYWORDS:
        for kw in keywords:
            if kw in text:
                if intent == Intent.PRICE_CHANGE and not has_commodity:
                    return Intent.ALERTS
                return intent

    if "lonjakan" in text or "peringatan" in text:
        return Intent.ALERTS

    if has_commodity:
        return Intent.PRICE_CHECK

    return Intent.UNKNOWN


def parse(text: str) -> ParseResult:
    normalized = _normalize(text)

    commodity_slug, message = extract_commodity(normalized)
    provinces = extract_provinces(normalized)
    period_days = extract_period(normalized)

    province_code = provinces[0] if provinces else None
    province_code2 = provinces[1] if len(provinces) > 1 else None

    if message is not None:
        return ParseResult(
            intent=Intent.UNKNOWN,
            commodity_slug=commodity_slug,
            province_code=province_code,
            province_code2=province_code2,
            period_days=period_days,
            message=message,
        )

    intent = _detect_intent(normalized, commodity_slug is not None)

    return ParseResult(
        intent=intent,
        commodity_slug=commodity_slug,
        province_code=province_code,
        province_code2=province_code2,
        period_days=period_days,
        message=None,
    )
