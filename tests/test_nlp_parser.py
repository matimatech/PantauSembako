from pantausembako.nlp.entities import COMMODITIES, COMMODITY_NAMES, build_alias_map
from pantausembako.nlp.intents import Intent
from pantausembako.nlp.parser import (
    ParseResult,
    extract_commodity,
    extract_period,
    extract_provinces,
    parse,
)


def test_commodity_names_lookup():
    assert COMMODITY_NAMES["cabai_rawit_merah"] == "Cabai Rawit Merah"
    assert len(COMMODITIES) == 9


def test_build_alias_map():
    items = ({"code": "73", "name": "Sulawesi Selatan"},)
    extra = {"73": ("sulsel", "makassar")}
    result = build_alias_map(
        items, key_field="code", name_field="name", extra_aliases=extra
    )
    assert result == {"73": ("sulawesi selatan", "sulsel", "makassar")}


def test_extract_commodity_basic():
    assert extract_commodity("harga cabai di sulsel") == ("cabai_rawit_merah", None)


def test_extract_commodity_alias():
    assert extract_commodity("berapa bamer") == ("bawang_merah", None)


def test_extract_commodity_ambiguous_bawang():
    slug, msg = extract_commodity("harga bawang hari ini")
    assert slug is None
    assert msg is not None
    assert "merah" in msg.lower() or "putih" in msg.lower()


def test_extract_commodity_bawang_merah_not_ambiguous():
    assert extract_commodity("harga bawang merah") == ("bawang_merah", None)


def test_extract_commodity_none():
    assert extract_commodity("halo selamat pagi") == (None, None)


def test_extract_provinces_single():
    assert extract_provinces("harga cabai di sulsel") == ["73"]


def test_extract_provinces_two():
    assert extract_provinces("bandingkan sulsel vs jakarta") == ["73", "31"]


def test_extract_provinces_none():
    assert extract_provinces("harga cabai") == []


def test_extract_period():
    assert extract_period("minggu ini") == 7
    assert extract_period("kemarin") == 2
    assert extract_period("hari ini") == 1
    assert extract_period("bulan ini") == 30


def test_extract_period_none():
    assert extract_period("harga cabai") is None


def test_parse_result_dataclass():
    r = ParseResult(
        intent=Intent.PRICE_CHECK,
        commodity_slug="cabai_rawit_merah",
        province_code="73",
        province_code2=None,
        period_days=1,
        message=None,
    )
    assert r.intent == Intent.PRICE_CHECK
    assert r.commodity_slug == "cabai_rawit_merah"


def test_parse_price_check():
    r = parse("harga cabai di sulsel")
    assert r.intent == Intent.PRICE_CHECK
    assert r.commodity_slug == "cabai_rawit_merah"
    assert r.province_code == "73"
    assert r.message is None


def test_parse_price_check_no_province():
    r = parse("harga beras berapa")
    assert r.intent == Intent.PRICE_CHECK
    assert r.commodity_slug == "beras_medium"
    assert r.province_code is None


def test_parse_cheapest():
    r = parse("di mana cabai paling murah")
    assert r.intent == Intent.CHEAPEST_PROVINCE
    assert r.commodity_slug == "cabai_rawit_merah"


def test_parse_most_expensive():
    r = parse("beras termahal di mana")
    assert r.intent == Intent.MOST_EXPENSIVE_PROVINCE


def test_parse_compare():
    r = parse("bandingkan cabai sulsel vs jakarta")
    assert r.intent == Intent.COMPARE_PROVINCES
    assert r.commodity_slug == "cabai_rawit_merah"
    assert r.province_code == "73"
    assert r.province_code2 == "31"


def test_parse_price_change():
    r = parse("cabai naik berapa")
    assert r.intent == Intent.PRICE_CHANGE
    assert r.commodity_slug == "cabai_rawit_merah"


def test_parse_alerts_no_commodity():
    r = parse("ada lonjakan harga")
    assert r.intent == Intent.ALERTS


def test_parse_savings():
    r = parse("hemat kulakan grosir sulsel")
    assert r.intent == Intent.SAVINGS
    assert r.province_code == "73"


def test_parse_list_provinces():
    r = parse("provinsi apa saja yang aktif")
    assert r.intent == Intent.LIST_PROVINCES


def test_parse_help():
    r = parse("halo bantu saya")
    assert r.intent == Intent.HELP


def test_parse_unknown():
    r = parse("asdfgh jkl")
    assert r.intent == Intent.UNKNOWN


def test_parse_ambiguous_sets_message():
    r = parse("harga bawang")
    assert r.message is not None
    assert r.commodity_slug is None


def test_parse_ambiguous_tone_neutral():
    r = parse("harga bawang")
    assert r.message is not None
    assert " lo " not in r.message.lower()
