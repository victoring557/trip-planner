"""Fixed exchange rates. Owner: Matt Lassiouve.

Rates are how many units of a currency you get for 1 EUR.
They are fixed for the course. They are not live market rates.

    EUR  1
    USD  1.10
    GBP  0.85
    CHF  0.95
    JPY  160
"""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")

# Units of this currency for 1 EUR.
RATES_PER_EUR: dict[str, Decimal] = {
    "EUR": Decimal(1),
    "USD": Decimal("1.10"),
    "GBP": Decimal("0.85"),
    "CHF": Decimal("0.95"),
    "JPY": Decimal(160),
}


class UnknownCurrency(Exception):
    """The code is not in the fixed rate table."""

    def __init__(self, code: str) -> None:
        self.code = code
        known = ", ".join(sorted(RATES_PER_EUR))
        super().__init__(f"Unknown currency: {code}. Known currencies: {known}.")


def normalize_currency(code: str) -> str:
    """Uppercase a currency code, or raise UnknownCurrency."""
    cleaned = code.strip().upper()
    if cleaned not in RATES_PER_EUR:
        raise UnknownCurrency(cleaned)
    return cleaned


def convert(amount: Decimal, from_currency: str, to_currency: str) -> Decimal:
    """Convert amount into to_currency and round to the nearest cent.

    Same currency is only rounded, so 10.00 EUR stays 10.00 EUR.
    """
    source = normalize_currency(from_currency)
    target = normalize_currency(to_currency)
    in_eur = Decimal(amount) / RATES_PER_EUR[source]
    converted = in_eur * RATES_PER_EUR[target]
    return converted.quantize(CENT, rounding=ROUND_HALF_UP)
