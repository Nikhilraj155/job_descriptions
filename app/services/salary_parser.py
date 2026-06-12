import re
from typing import Optional, Tuple
from app.utils.logger import get_logger

logger = get_logger(__name__)

_CURRENCY_MAP = {
    "$": "USD", "usd": "USD", "dollar": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR",
    "£": "GBP", "gbp": "GBP", "pound": "GBP",
    "₹": "INR", "inr": "INR", "rupee": "INR",
    "¥": "JPY", "jpy": "JPY", "yen": "JPY",
}

_TIME_UNITS = r"(?:year|month|week|day|hour|yr|mo|wk|hr)s?"
_NEGATIVE_LOOKAHEAD = rf"(?!\s*[-–]\s*\d+\s*{_TIME_UNITS})"

_SALARY_PATTERNS = [
    r"(?:salary|compensation|pay|remuneration|stipend|package|annual|CTC)\s*(?:range|:)?\s*[\$€£₹]?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*[-–to]+\s*[\$€£₹]?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)",
    r"(?:salary|compensation|pay|remuneration|stipend|package|annual|CTC)\s*(?:range|:)?\s*[\$€£₹]?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)",
    r"(?:(?:USD|EUR|GBP|INR|CAD|AUD)\s*)?[\$€£₹]\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*[-–to]+\s*[\$€£₹]?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(?:per|/|annually|year|month|hr|hour|pa|p\.a)",
    r"(?:(?:USD|EUR|GBP|INR|CAD|AUD)\s*)?[\$€£₹]\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*[-–to]+\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*[kK]",
    r"(?:up to|maximum of|max\.?)\s*[\$€£₹]\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)",
    r"(?:USD|EUR|GBP|INR|CAD|AUD)\s+(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*[-–to]+\s*(?:USD|EUR|GBP|INR|CAD|AUD)\s+(\d{1,3}(?:,\d{3})*(?:\.\d+)?)",
]


class SalaryParserService:
    @staticmethod
    def _parse_number(value: Optional[str]) -> float:
        if not value:
            return 0.0
        cleaned = value.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("₹", "").strip()
        try:
            num = float(cleaned)
            if "k" in value.lower():
                num *= 1000
            return num
        except ValueError:
            return 0.0

    @staticmethod
    def _detect_currency(text: str) -> Optional[str]:
        for symbol, code in _CURRENCY_MAP.items():
            if symbol in text:
                return code.upper()
        if any(c in text.upper() for c in ["USD", "EUR", "GBP", "INR", "CAD", "AUD"]):
            for code in ["USD", "EUR", "GBP", "INR", "CAD", "AUD"]:
                if code in text.upper():
                    return code
        return "USD"

    @staticmethod
    def parse_salary(text: str) -> Tuple[Optional[float], Optional[float], Optional[str]]:
        normalized = " ".join(text.split())

        for pattern in _SALARY_PATTERNS:
            match = re.search(pattern, normalized, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) >= 2 and groups[1]:
                    min_val = SalaryParserService._parse_number(groups[0])
                    max_val = SalaryParserService._parse_number(groups[1])
                    currency = SalaryParserService._detect_currency(match.group(0))
                    return min_val, max_val, currency
                elif len(groups) >= 1:
                    min_val = SalaryParserService._parse_number(groups[0])
                    currency = SalaryParserService._detect_currency(match.group(0))
                    return min_val, None, currency

        return None, None, None
