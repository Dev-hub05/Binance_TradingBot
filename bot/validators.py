"""
Input validation for trading bot parameters.

Every public function either returns a cleaned value or raises
``ValidationError`` with a human-readable message.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------


class ValidationError(Exception):
    """Raised when one or more user inputs fail validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}
SYMBOL_PATTERN = re.compile(r"^[A-Z]{2,10}USDT$")

# ---------------------------------------------------------------------------
# Individual validators
# ---------------------------------------------------------------------------


def validate_symbol(symbol: str) -> str:
    """Return upper-cased symbol or raise if malformed."""
    symbol = symbol.strip().upper()
    if not SYMBOL_PATTERN.match(symbol):
        raise ValidationError(
            [f"Invalid symbol '{symbol}'. Expected format: e.g. BTCUSDT, ETHUSDT"]
        )
    return symbol


def validate_side(side: str) -> str:
    """Return upper-cased side or raise if not BUY/SELL."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(
            [f"Invalid side '{side}'. Must be BUY or SELL."]
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Return upper-cased order type or raise if unsupported."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            [f"Invalid order type '{order_type}'. "
             f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}"]
        )
    return order_type


def validate_quantity(quantity: float) -> float:
    """Return quantity or raise if non-positive."""
    if quantity <= 0:
        raise ValidationError(
            [f"Quantity must be a positive number, got {quantity}."]
        )
    return quantity


def validate_price(price: float | None, order_type: str) -> float | None:
    """Validate price is provided and positive for LIMIT / STOP_LIMIT orders."""
    if order_type in ("LIMIT", "STOP_LIMIT"):
        if price is None or price <= 0:
            raise ValidationError(
                [f"Price is required and must be positive for {order_type} orders."]
            )
    return price


def validate_stop_price(
    stop_price: float | None, order_type: str
) -> float | None:
    """Validate stop price is provided and positive for STOP_LIMIT orders."""
    if order_type == "STOP_LIMIT":
        if stop_price is None or stop_price <= 0:
            raise ValidationError(
                ["Stop price is required and must be positive for STOP_LIMIT orders."]
            )
    return stop_price


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


@dataclass
class ValidatedOrder:
    """Container for fully validated order parameters."""

    symbol: str
    side: str
    order_type: str
    quantity: float
    price: float | None = None
    stop_price: float | None = None


def validate_order_params(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
    stop_price: float | None = None,
) -> ValidatedOrder:
    """Run all validators and return a ``ValidatedOrder``.

    Collects *all* errors before raising, so the user can fix
    everything in a single pass rather than playing whack-a-mole.
    """
    errors: list[str] = []
    cleaned_symbol = symbol
    cleaned_side = side
    cleaned_type = order_type

    for fn, val in [
        (validate_symbol, symbol),
        (validate_side, side),
        (validate_order_type, order_type),
        (validate_quantity, quantity),
    ]:
        try:
            result = fn(val)
            # Capture cleaned values
            if fn is validate_symbol:
                cleaned_symbol = result
            elif fn is validate_side:
                cleaned_side = result
            elif fn is validate_order_type:
                cleaned_type = result
        except ValidationError as exc:
            errors.extend(exc.errors)

    # Price / stop-price depend on cleaned order type
    try:
        validate_price(price, cleaned_type)
    except ValidationError as exc:
        errors.extend(exc.errors)

    try:
        validate_stop_price(stop_price, cleaned_type)
    except ValidationError as exc:
        errors.extend(exc.errors)

    if errors:
        raise ValidationError(errors)

    return ValidatedOrder(
        symbol=cleaned_symbol,
        side=cleaned_side,
        order_type=cleaned_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )
