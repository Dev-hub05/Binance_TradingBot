"""
Low-level Binance Futures REST client.

Handles authentication (HMAC-SHA256), request dispatch, and error mapping.
All HTTP traffic flows through :meth:`_request` for consistent logging.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from urllib.parse import urlencode

import httpx

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response."""

    def __init__(self, code: int, message: str, http_status: int) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message}")


class NetworkError(Exception):
    """Raised on transport-level failures (timeout, DNS, etc.)."""


class AuthenticationError(BinanceAPIError):
    """Raised when the API rejects credentials (codes -2014, -2015)."""


# ---------------------------------------------------------------------------
# Error-code mapping
# ---------------------------------------------------------------------------
_AUTH_CODES = {-2014, -2015}

_FRIENDLY_MESSAGES: dict[int, str] = {
    -1111: "Precision is over the maximum for this symbol.",
    -2019: "Insufficient margin to place this order.",
    -1102: "A mandatory parameter was missing or malformed.",
    -1121: "Invalid symbol — check the trading pair name.",
    -4003: "Quantity is below the minimum for this symbol.",
}

# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class BinanceClient:
    """Synchronous REST client for Binance USDT-M Futures.

    Args:
        api_key:   Testnet API key.
        api_secret: Testnet API secret.
        base_url:  API base URL (default: testnet).
        timeout:   HTTP timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = "https://testnet.binancefuture.com",
        timeout: float = 15.0,
        mock: bool = False,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._mock = mock
        self._http = httpx.Client(
            base_url=self._base_url,
            timeout=timeout,
            headers={
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )

    # ------------------------------------------------------------------
    # Authentication helpers
    # ------------------------------------------------------------------

    def _timestamp(self) -> int:
        """Current UTC time in milliseconds."""
        return int(time.time() * 1000)

    def _sign(self, params: dict[str, Any]) -> dict[str, Any]:
        """Add ``timestamp`` and HMAC-SHA256 ``signature`` to *params*."""
        params["timestamp"] = self._timestamp()
        params["recvWindow"] = 5000
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode(),
            query_string.encode(),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ------------------------------------------------------------------
    # Core request dispatcher
    # ------------------------------------------------------------------

    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        signed: bool = True,
    ) -> dict[str, Any]:
        """Send an HTTP request and return the parsed JSON response.

        Logs the request details and handles error mapping.

        Raises:
            AuthenticationError: Invalid API key / signature.
            BinanceAPIError:     Any other API-level error.
            NetworkError:        Transport failures.
        """
        params = dict(params or {})

        if self._mock:
            return self._mock_request(method, endpoint, params)

        if signed:
            params = self._sign(params)

        url = endpoint
        logger.debug(
            "→ %s %s | params=%s",
            method.upper(),
            url,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            response = self._http.request(method, url, params=params)
        except httpx.TimeoutException as exc:
            logger.error("Network timeout: %s", exc)
            raise NetworkError(f"Request timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            logger.error("Network error: %s", exc)
            raise NetworkError(f"HTTP transport error: {exc}") from exc

        # --- Parse response ------------------------------------------------
        logger.debug("← %s | body=%s", response.status_code, response.text[:500])

        if response.status_code >= 400:
            self._handle_error(response)

        return response.json()

    def _mock_request(
        self, method: str, endpoint: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        """Generate realistic mock data locally without hits to the live API."""
        import random

        logger.debug(
            "[MOCK] → %s %s | params=%s", method.upper(), endpoint, params
        )
        time.sleep(0.1)  # Simulate network latency

        if endpoint == "/fapi/v1/time":
            return {"serverTime": self._timestamp()}

        elif endpoint == "/fapi/v1/exchangeInfo":
            return {
                "symbols": [
                    {
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "baseAsset": "BTC",
                        "quoteAsset": "USDT",
                        "pricePrecision": 2,
                        "quantityPrecision": 3,
                        "filters": [
                            {
                                "filterType": "LOT_SIZE",
                                "minQty": "0.001",
                                "maxQty": "1000",
                                "stepSize": "0.001",
                            },
                            {
                                "filterType": "PRICE_FILTER",
                                "minPrice": "0.01",
                                "maxPrice": "1000000",
                                "tickSize": "0.1",
                            },
                        ],
                    },
                    {
                        "symbol": "ETHUSDT",
                        "status": "TRADING",
                        "baseAsset": "ETH",
                        "quoteAsset": "USDT",
                        "pricePrecision": 2,
                        "quantityPrecision": 3,
                        "filters": [
                            {
                                "filterType": "LOT_SIZE",
                                "minQty": "0.001",
                                "maxQty": "10000",
                                "stepSize": "0.001",
                            },
                            {
                                "filterType": "PRICE_FILTER",
                                "minPrice": "0.01",
                                "maxPrice": "1000000",
                                "tickSize": "0.01",
                            },
                        ],
                    },
                ]
            }

        elif endpoint == "/fapi/v1/order":
            order_id = random.randint(100000000, 999999999)
            symbol = params.get("symbol", "BTCUSDT")
            side = params.get("side", "BUY")
            otype = params.get("type", "MARKET")
            qty = str(params.get("quantity", "0.0"))
            price = str(params.get("price", "0.0"))
            stop_price = str(params.get("stopPrice", "0.0"))
            tif = params.get("timeInForce", "GTC")

            if otype == "MARKET":
                status = "FILLED"
                avg_price = "69120.50" if symbol == "BTCUSDT" else "3520.10"
                exec_qty = qty
            else:
                status = "NEW"
                avg_price = "0.0"
                exec_qty = "0.0"

            response_data = {
                "orderId": order_id,
                "symbol": symbol,
                "side": side,
                "type": otype,
                "status": status,
                "origQty": qty,
                "executedQty": exec_qty,
                "price": price,
                "avgPrice": avg_price,
                "timeInForce": tif,
            }
            if otype == "STOP":
                response_data["stopPrice"] = stop_price

            logger.debug("[MOCK] ← 200 | body=%s", response_data)
            return response_data

        raise BinanceAPIError(404, "Endpoint not found in mock router", 404)


    def _handle_error(self, response: httpx.Response) -> None:
        """Parse a Binance error response and raise the appropriate exception."""
        try:
            body = response.json()
            code = body.get("code", response.status_code)
            msg = body.get("msg", response.text)
        except Exception:
            code = response.status_code
            msg = response.text

        # Add friendly hint if available
        friendly = _FRIENDLY_MESSAGES.get(code)
        if friendly:
            msg = f"{msg} — {friendly}"

        logger.error(
            "API error %s (HTTP %s): %s", code, response.status_code, msg
        )

        if code in _AUTH_CODES:
            raise AuthenticationError(code, msg, response.status_code)
        raise BinanceAPIError(code, msg, response.status_code)

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def server_time(self) -> dict[str, Any]:
        """``GET /fapi/v1/time`` — test connectivity and get server time."""
        return self._request("GET", "/fapi/v1/time", signed=False)

    def exchange_info(self) -> dict[str, Any]:
        """``GET /fapi/v1/exchangeInfo`` — trading rules and symbol info."""
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def futures_create_order(self, **params: Any) -> dict[str, Any]:
        """``POST /fapi/v1/order`` — place a new futures order.

        Accepts any keyword arguments supported by the Binance API:
        ``symbol``, ``side``, ``type``, ``quantity``, ``price``,
        ``timeInForce``, ``stopPrice``, etc.
        """
        return self._request("POST", "/fapi/v1/order", params=params)

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._http.close()

    def __enter__(self) -> "BinanceClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
