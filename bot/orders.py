"""
Order placement logic for Binance USDT-M Futures.

Translates validated user intent into API calls and returns
structured ``OrderResult`` objects.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from bot.client import BinanceClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OrderResult:
    """Structured representation of an order API response."""

    order_id: int
    symbol: str
    side: str
    order_type: str
    status: str
    orig_qty: str
    executed_qty: str
    price: str
    avg_price: str
    time_in_force: str

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "OrderResult":
        """Build an ``OrderResult`` from a raw Binance API response dict."""
        return cls(
            order_id=data.get("orderId", 0),
            symbol=data.get("symbol", ""),
            side=data.get("side", ""),
            order_type=data.get("type", ""),
            status=data.get("status", ""),
            orig_qty=data.get("origQty", "0"),
            executed_qty=data.get("executedQty", "0"),
            price=data.get("price", "0"),
            avg_price=data.get("avgPrice", "0"),
            time_in_force=data.get("timeInForce", ""),
        )


# ---------------------------------------------------------------------------
# Order placement functions
# ---------------------------------------------------------------------------


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
) -> OrderResult:
    """Place a **MARKET** order.

    Market orders execute immediately at the best available price.
    No ``price`` or ``timeInForce`` is needed.
    """
    logger.info(
        "Placing MARKET %s order: %s × %s", side, symbol, quantity
    )

    response = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="MARKET",
        quantity=quantity,
    )

    result = OrderResult.from_api(response)
    logger.info(
        "MARKET order placed — id=%s status=%s execQty=%s avgPrice=%s",
        result.order_id,
        result.status,
        result.executed_qty,
        result.avg_price,
    )
    return result


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
) -> OrderResult:
    """Place a **LIMIT** order (GTC — Good Till Canceled).

    The order sits on the book until the market reaches ``price``
    or it is manually cancelled.
    """
    logger.info(
        "Placing LIMIT %s order: %s × %s @ %s",
        side,
        symbol,
        quantity,
        price,
    )

    response = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="LIMIT",
        quantity=quantity,
        price=price,
        timeInForce="GTC",
    )

    result = OrderResult.from_api(response)
    logger.info(
        "LIMIT order placed — id=%s status=%s",
        result.order_id,
        result.status,
    )
    return result


def place_stop_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    stop_price: float,
) -> OrderResult:
    """Place a **STOP-LIMIT** order (GTC).

    When the market reaches ``stop_price``, a LIMIT order at ``price``
    is placed on the book.  Useful for automated stop-losses or
    conditional entries.
    """
    logger.info(
        "Placing STOP_LIMIT %s order: %s × %s @ %s (trigger: %s)",
        side,
        symbol,
        quantity,
        price,
        stop_price,
    )

    response = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="STOP",
        quantity=quantity,
        price=price,
        stopPrice=stop_price,
        timeInForce="GTC",
    )

    result = OrderResult.from_api(response)
    logger.info(
        "STOP_LIMIT order placed — id=%s status=%s",
        result.order_id,
        result.status,
    )
    return result
