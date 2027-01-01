from enum import StrEnum


class Intent(StrEnum):
    PRICE_CHECK = "price_check"
    PRICE_CHANGE = "price_change"
    COMPARE_PROVINCES = "compare_provinces"
    CHEAPEST_PROVINCE = "cheapest_province"
    MOST_EXPENSIVE_PROVINCE = "most_expensive_province"
    TREND = "trend"
    SAVINGS = "savings"
    ALERTS = "alerts"
    LIST_PROVINCES = "list_provinces"
    HELP = "help"
    UNKNOWN = "unknown"
