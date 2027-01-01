from collections.abc import Iterable, Mapping


EXTRA_COMMODITY_ALIASES: dict[str, tuple[str, ...]] = {
    "beras_medium": ("beras",),
    "cabai_rawit_merah": ("cabai rawit", "cabe rawit", "cabai", "cabe"),
    "bawang_merah": ("bamer",),
    "bawang_putih": ("baput",),
    "telur_ayam_ras": ("telur ayam", "telur"),
    "minyak_goreng_curah": ("minyak curah", "minyak goreng", "minyak"),
    "daging_sapi": ("sapi",),
    "daging_ayam_ras": ("daging ayam", "ayam ras", "ayam"),
    "gula_pasir": ("gula",),
}

EXTRA_PROVINCE_ALIASES: dict[str, tuple[str, ...]] = {
    "73": ("sulsel", "makassar", "mks"),
    "31": ("jakarta", "dki"),
    "32": ("jabar", "bandung"),
    "33": ("jateng", "semarang"),
    "35": ("jatim", "surabaya"),
    "12": ("sumut", "medan"),
}

AMBIGUOUS_COMMODITIES: dict[str, tuple[str, ...]] = {
    "bawang": ("bawang_merah", "bawang_putih"),
    "daging": ("daging_sapi", "daging_ayam_ras"),
}

PERIOD_ALIASES: dict[int, tuple[str, ...]] = {
    1: ("hari ini", "sekarang", "terbaru"),
    2: ("kemarin",),
    7: ("minggu ini", "seminggu", "7 hari"),
    14: ("dua minggu", "14 hari"),
    30: ("bulan ini", "sebulan", "30 hari"),
}

COMMODITIES: tuple[dict[str, str], ...] = (
    {"slug": "beras_medium", "name": "Beras Medium"},
    {"slug": "cabai_rawit_merah", "name": "Cabai Rawit Merah"},
    {"slug": "bawang_merah", "name": "Bawang Merah"},
    {"slug": "bawang_putih", "name": "Bawang Putih"},
    {"slug": "telur_ayam_ras", "name": "Telur Ayam Ras"},
    {"slug": "minyak_goreng_curah", "name": "Minyak Goreng Curah"},
    {"slug": "daging_sapi", "name": "Daging Sapi"},
    {"slug": "daging_ayam_ras", "name": "Daging Ayam Ras"},
    {"slug": "gula_pasir", "name": "Gula Pasir"},
)

COMMODITY_NAMES: dict[str, str] = {c["slug"]: c["name"] for c in COMMODITIES}


def build_alias_map(
    canonical_items: Iterable[Mapping[str, str]],
    *,
    key_field: str,
    name_field: str,
    extra_aliases: Mapping[str, tuple[str, ...]],
) -> dict[str, tuple[str, ...]]:
    """Build aliases from canonical names plus optional curated aliases."""
    result: dict[str, tuple[str, ...]] = {}

    for item in canonical_items:
        key = item[key_field]
        official_name = item[name_field].lower()
        aliases = (official_name, *extra_aliases.get(key, ()))
        result[key] = tuple(dict.fromkeys(aliases))

    return result
