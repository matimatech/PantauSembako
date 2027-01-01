from pantausembako.nlp.entities import COMMODITIES, COMMODITY_NAMES, build_alias_map
from pantausembako.nlp.intents import Intent
from pantausembako.nlp.parser import (
    ParseResult,
    extract_commodity,
    extract_period,
    extract_provinces,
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
