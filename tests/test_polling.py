from unittest.mock import patch

from pantausembako.bot.polling import handle_command


def test_slash_command_still_works():
    with patch("pantausembako.bot.polling.fetch_dashboard_summary") as mock:
        mock.return_value = {
            "province": {"name": "Sulsel"},
            "commodities": [],
            "updated_at": "-",
        }
        handle_command("/harga sulsel")
        mock.assert_called_once()


def test_natural_language_price_check():
    with patch("pantausembako.bot.polling.format_commodity_check_message") as mock:
        mock.return_value = "cabai info"
        result = handle_command("harga cabai di sulsel")
        mock.assert_called_once()


def test_natural_language_cheapest():
    with patch("pantausembako.bot.polling.format_province_price_ranking") as mock:
        mock.return_value = "ranking"
        result = handle_command("di mana cabai paling murah")
        mock.assert_called_once()


def test_natural_language_compare():
    with patch("pantausembako.bot.polling.format_compare_provinces_message") as mock:
        mock.return_value = "comparison"
        result = handle_command("bandingkan cabai sulsel vs jakarta")
        mock.assert_called_once()


def test_natural_language_ambiguous():
    result = handle_command("harga bawang")
    assert "merah" in result.lower() or "putih" in result.lower()


def test_natural_language_unknown():
    result = handle_command("asdfgh jkl")
    assert "bantuan" in result.lower() or "bantu" in result.lower() or "perintah" in result.lower()


def test_intent_without_commodity_asks():
    result = handle_command("di mana paling murah")
    assert "bahan" in result.lower()
