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
