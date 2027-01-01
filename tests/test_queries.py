import pytest

from tests.conftest import skip_no_db
from pantausembako.web.queries import fetch_commodity_prices_across_provinces


@skip_no_db
def test_cross_province_prices_structure():
    rows = fetch_commodity_prices_across_provinces("cabai_rawit_merah")
    if not rows:
        pytest.skip("No data for cabai_rawit_merah")
    row = rows[0]
    assert "province_code" in row
    assert "province_name" in row
    assert "price_idr" in row
    assert "price_date" in row
    assert all(r["price_idr"] is not None for r in rows)


@skip_no_db
def test_cross_province_prices_ordered_ascending():
    rows = fetch_commodity_prices_across_provinces("cabai_rawit_merah")
    if not rows:
        pytest.skip("No data for cabai_rawit_merah")
    prices = [r["price_idr"] for r in rows]
    assert prices == sorted(prices)


from pantausembako.web.queries import fetch_price_change


@skip_no_db
def test_price_change_structure():
    rows = fetch_price_change(commodity_slug="cabai_rawit_merah", province_code="73")
    if not rows:
        pytest.skip("No data for cabai_rawit_merah in province 73")
    row = rows[0]
    assert "commodity_slug" in row
    assert "province_name" in row
    assert "price_idr" in row
    assert "pct_vs_prev_day" in row


@skip_no_db
def test_price_change_all_commodities():
    rows = fetch_price_change(province_code="73")
    if not rows:
        pytest.skip("No data for province 73")
    slugs = {r["commodity_slug"] for r in rows}
    assert len(slugs) >= 1
