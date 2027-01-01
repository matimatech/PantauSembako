from pantausembako.bot.notifier import (
    format_compare_provinces_message,
    format_price_change_message,
    format_province_price_ranking,
)


def test_ranking_cheapest():
    prices = [
        {
            "province_code": "31",
            "province_name": "DKI Jakarta",
            "price_idr": 50000,
            "price_date": "2027-01-01",
        },
        {
            "province_code": "73",
            "province_name": "Sulsel",
            "price_idr": 60000,
            "price_date": "2027-01-01",
        },
    ]
    msg = format_province_price_ranking("Cabai Rawit Merah", prices, cheapest=True)
    assert "DKI Jakarta" in msg
    assert "50.000" in msg
    assert "Sulsel" in msg


def test_ranking_most_expensive():
    prices = [
        {
            "province_code": "31",
            "province_name": "DKI Jakarta",
            "price_idr": 50000,
            "price_date": "2027-01-01",
        },
        {
            "province_code": "73",
            "province_name": "Sulsel",
            "price_idr": 60000,
            "price_date": "2027-01-01",
        },
    ]
    msg = format_province_price_ranking("Cabai", prices, cheapest=False)
    assert "Sulsel" in msg
    assert msg.index("Sulsel") < msg.index("DKI Jakarta")


def test_ranking_empty():
    msg = format_province_price_ranking("Gula Pasir", [], cheapest=True)
    assert "belum ada data" in msg.lower()


def test_compare_provinces_with_commodity():
    summary1 = {
        "province": {"name": "Sulsel"},
        "commodities": [
            {
                "slug": "cabai_rawit_merah",
                "name": "Cabai Rawit Merah",
                "unit": "kg",
                "retail_price_idr": 60000,
            }
        ],
    }
    summary2 = {
        "province": {"name": "DKI Jakarta"},
        "commodities": [
            {
                "slug": "cabai_rawit_merah",
                "name": "Cabai Rawit Merah",
                "unit": "kg",
                "retail_price_idr": 50000,
            }
        ],
    }
    msg = format_compare_provinces_message(
        summary1, summary2, commodity_slug="cabai_rawit_merah"
    )
    assert "Sulsel" in msg
    assert "DKI Jakarta" in msg
    assert "60.000" in msg
    assert "50.000" in msg


def test_price_change_basic():
    rows = [
        {
            "commodity_name": "Cabai Rawit Merah",
            "province_name": "Sulsel",
            "unit": "kg",
            "price_idr": 60000,
            "prev_day_price": 55000,
            "pct_vs_prev_day": 9.1,
            "price_date": "2027-01-01",
        },
    ]
    msg = format_price_change_message(rows)
    assert "Cabai Rawit Merah" in msg
    assert "Sulsel" in msg
    assert "+9,1%" in msg


def test_price_change_empty():
    msg = format_price_change_message([])
    assert "belum ada" in msg.lower()


def test_compare_provinces_commodity_only_in_province2():
    summary1 = {
        "province": {"name": "Sulsel"},
        "commodities": [],
    }
    summary2 = {
        "province": {"name": "DKI Jakarta"},
        "commodities": [
            {
                "slug": "cabai_rawit_merah",
                "name": "Cabai Rawit Merah",
                "unit": "kg",
                "retail_price_idr": 50000,
            }
        ],
    }
    msg = format_compare_provinces_message(
        summary1, summary2, commodity_slug="cabai_rawit_merah"
    )
    assert "Cabai Rawit Merah" in msg
    assert "DKI Jakarta" in msg
    assert "belum ada data" in msg.lower()
