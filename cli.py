#!/usr/bin/env python3
"""
CLI entry point for the Binance Futures Testnet Trading Bot.

Usage examples:
    python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
    python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.05 --price 3500
    python cli.py order --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 99000 --stop-price 100000
    python cli.py ping
    python cli.py info --symbol BTCUSDT
"""

from __future__ import annotations

import os
import sys
from typing import Optional

import typer
from dotenv import load_dotenv
from rich import print as rprint
from rich.panel import Panel
from rich.table import Table

from bot.client import (
    AuthenticationError,
    BinanceAPIError,
    BinanceClient,
    NetworkError,
)
from bot.logging_config import setup_logging
from bot.orders import (
    OrderResult,
    place_limit_order,
    place_market_order,
    place_stop_limit_order,
)
from bot.validators import ValidationError, validate_order_params

# ---------------------------------------------------------------------------
# Typer app
# ---------------------------------------------------------------------------
app = typer.Typer(
    name="trading-bot",
    help="Binance Futures Testnet Trading Bot - place MARKET, LIMIT, and STOP_LIMIT orders.",
    add_completion=False,
    rich_markup_mode="rich",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_client(force_mock: bool = False) -> BinanceClient:
    """Load API credentials from ``.env`` and return a configured client.

    If credentials are missing or force_mock is True, returns a mock client.
    """
    load_dotenv()

    api_key = os.getenv("BINANCE_API_KEY", "")
    api_secret = os.getenv("BINANCE_API_SECRET", "")
    base_url = os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")

    # Detect if we should use mock mode
    is_missing = (
        not api_key
        or api_key == "your_testnet_api_key_here"
        or not api_secret
        or api_secret == "your_testnet_api_secret_here"
    )

    if force_mock or is_missing:
        rprint("[bold yellow]! Running in Mock / Simulation Mode (No real API credentials used)[/]")
        return BinanceClient(
            api_key="MOCK_KEY",
            api_secret="MOCK_SECRET",
            base_url=base_url,
            mock=True,
        )

    return BinanceClient(
        api_key=api_key, api_secret=api_secret, base_url=base_url, mock=False
    )



def _render_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None,
    stop_price: float | None,
) -> None:
    """Print a styled panel summarizing the order request."""
    lines = [
        f"[bold]Symbol[/]      : {symbol}",
        f"[bold]Side[/]        : {'[green]BUY[/]' if side == 'BUY' else '[red]SELL[/]'}",
        f"[bold]Type[/]        : {order_type}",
        f"[bold]Quantity[/]    : {quantity}",
    ]
    if price is not None:
        lines.append(f"[bold]Price[/]       : {price}")
    if stop_price is not None:
        lines.append(f"[bold]Stop Price[/]  : {stop_price}")

    rprint(Panel("\n".join(lines), title="Order Request", border_style="cyan"))


def _render_result(result: OrderResult) -> None:
    """Print a styled table with the order response."""
    table = Table(title="Order Response", border_style="green", show_header=False)
    table.add_column("Field", style="bold")
    table.add_column("Value")

    table.add_row("Order ID", str(result.order_id))
    table.add_row("Symbol", result.symbol)
    table.add_row("Side", result.side)
    table.add_row("Type", result.order_type)
    table.add_row("Status", f"[bold green]{result.status}[/]" if result.status == "FILLED" else result.status)
    table.add_row("Quantity", result.orig_qty)
    table.add_row("Executed Qty", result.executed_qty)
    table.add_row("Price", result.price)
    table.add_row("Avg Price", result.avg_price)
    table.add_row("Time in Force", result.time_in_force or "-")

    rprint(table)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@app.command()
def order(
    symbol: str = typer.Option(..., "--symbol", "-s", help="Trading pair, e.g. BTCUSDT"),
    side: str = typer.Option(..., "--side", help="BUY or SELL"),
    order_type: str = typer.Option(..., "--type", "-t", help="MARKET, LIMIT, or STOP_LIMIT"),
    quantity: float = typer.Option(..., "--quantity", "-q", help="Order quantity"),
    price: Optional[float] = typer.Option(None, "--price", "-p", help="Limit price (required for LIMIT / STOP_LIMIT)"),
    stop_price: Optional[float] = typer.Option(None, "--stop-price", help="Trigger price (required for STOP_LIMIT)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
    mock: bool = typer.Option(False, "--mock", help="Force mock/simulation mode"),
) -> None:
    """Place a futures order on Binance Testnet."""
    setup_logging(verbose=verbose)

    # --- Validate ----------------------------------------------------------
    try:
        validated = validate_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as exc:
        for err in exc.errors:
            rprint(f"[bold red]X[/] {err}")
        raise typer.Exit(code=1)

    # --- Show request summary ----------------------------------------------
    _render_request_summary(
        validated.symbol,
        validated.side,
        validated.order_type,
        validated.quantity,
        validated.price,
        validated.stop_price,
    )

    # --- Place order -------------------------------------------------------
    client = _load_client(force_mock=mock)
    try:
        if validated.order_type == "MARKET":
            result = place_market_order(
                client, validated.symbol, validated.side, validated.quantity
            )
        elif validated.order_type == "LIMIT":
            assert validated.price is not None
            result = place_limit_order(
                client,
                validated.symbol,
                validated.side,
                validated.quantity,
                validated.price,
            )
        elif validated.order_type == "STOP_LIMIT":
            assert validated.price is not None
            assert validated.stop_price is not None
            result = place_stop_limit_order(
                client,
                validated.symbol,
                validated.side,
                validated.quantity,
                validated.price,
                validated.stop_price,
            )
        else:
            rprint(f"[bold red]X[/] Unsupported order type: {validated.order_type}")
            raise typer.Exit(code=1)

        rprint("\n[bold green]OK - Order placed successfully![/]\n")
        _render_result(result)

    except AuthenticationError as exc:
        rprint(f"\n[bold red]X Authentication failed:[/] {exc.message}")
        rprint("[dim]Check your API key and secret in .env[/]")
        raise typer.Exit(code=1)
    except BinanceAPIError as exc:
        rprint(f"\n[bold red]X Order failed[/] (code {exc.code}): {exc.message}")
        raise typer.Exit(code=1)
    except NetworkError as exc:
        rprint(f"\n[bold red]X Network error:[/] {exc}")
        rprint("[dim]Check your internet connection and the base URL in .env[/]")
        raise typer.Exit(code=1)
    finally:
        client.close()


@app.command()
def ping(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
    mock: bool = typer.Option(False, "--mock", help="Force mock/simulation mode"),
) -> None:
    """Test API connectivity and display server time."""
    setup_logging(verbose=verbose)
    client = _load_client(force_mock=mock)
    try:
        data = client.server_time()
        server_ts = data.get("serverTime", "unknown")
        rprint(f"[bold green]OK - Connected![/]  Server time: {server_ts}")
    except (BinanceAPIError, NetworkError) as exc:
        rprint(f"[bold red]X Connection failed:[/] {exc}")
        raise typer.Exit(code=1)
    finally:
        client.close()


@app.command()
def info(
    symbol: str = typer.Option(..., "--symbol", "-s", help="Trading pair, e.g. BTCUSDT"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
    mock: bool = typer.Option(False, "--mock", help="Force mock/simulation mode"),
) -> None:
    """Show exchange info for a trading pair."""
    setup_logging(verbose=verbose)
    symbol = symbol.strip().upper()
    client = _load_client(force_mock=mock)
    try:
        data = client.exchange_info()
        symbols = {s["symbol"]: s for s in data.get("symbols", [])}
        if symbol not in symbols:
            rprint(f"[bold red]X[/] Symbol '{symbol}' not found on exchange.")
            raise typer.Exit(code=1)

        sym = symbols[symbol]
        table = Table(title=f"{symbol} - Exchange Info", border_style="blue", show_header=False)
        table.add_column("Field", style="bold")
        table.add_column("Value")

        table.add_row("Status", sym.get("status", "?"))
        table.add_row("Base Asset", sym.get("baseAsset", "?"))
        table.add_row("Quote Asset", sym.get("quoteAsset", "?"))
        table.add_row("Price Precision", str(sym.get("pricePrecision", "?")))
        table.add_row("Qty Precision", str(sym.get("quantityPrecision", "?")))

        # Extract key filters
        for filt in sym.get("filters", []):
            ftype = filt.get("filterType", "")
            if ftype == "LOT_SIZE":
                table.add_row("Min Qty", filt.get("minQty", "?"))
                table.add_row("Max Qty", filt.get("maxQty", "?"))
                table.add_row("Step Size", filt.get("stepSize", "?"))
            elif ftype == "PRICE_FILTER":
                table.add_row("Min Price", filt.get("minPrice", "?"))
                table.add_row("Max Price", filt.get("maxPrice", "?"))
                table.add_row("Tick Size", filt.get("tickSize", "?"))

        rprint(table)
    except (BinanceAPIError, NetworkError) as exc:
        rprint(f"[bold red]X Failed:[/] {exc}")
        raise typer.Exit(code=1)
    finally:
        client.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app()
