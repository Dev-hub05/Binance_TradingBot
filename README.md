# Binance Futures Testnet Trading Bot

A lightweight, modular CLI tool to place orders on the Binance Futures Testnet (USDT-M) using Python.

This project uses direct REST calls to the Binance API (via `httpx`) with HMAC-SHA256 request signing, ensuring full visibility into request headers, signing payloads, and response structures.

---

## Key Features

- **Order Types Supported**: Market, Limit, and Stop-Limit.
- **Built-in Simulation Mode**: Allows running the bot offline. If your API keys are not set, it automatically simulates orders locally so you can test CLI outputs and logging without hitting the live testnet.
- **Robust Client-Side Validation**: Validates symbol formats, quantities, and prices *before* hitting the network, aggregating all validation errors into a single, clean terminal message.
- **Detailed Logging**: Logs full request payloads, signature generation details, and raw API responses to a rotating debug file (`logs/trading_bot.log`) while keeping terminal prints concise and readable.

---

## Quick Start

### 1. Installation

Set up a virtual environment and install the required dependencies:

```bash
# Clone the repository and navigate to the directory
cd trading_bot

# Create and activate a virtual environment
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Run in Simulation Mode

If you don't have Binance Testnet API keys yet, you can test the CLI immediately. The tool will automatically detect that keys are missing and run in simulation mode:

```bash
# Verify connectivity
python cli.py ping

# Place a mock Market Buy order
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Place a mock Limit Sell order
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.05 --price 3500.00
```

### 3. Connect to the Live Testnet

To place real orders on the testnet:
1. Register/log in at [testnet.binancefuture.com](https://testnet.binancefuture.com).
2. Generate an API Key and Secret from the **API Key** tab.
3. Copy the template configuration file:
   ```bash
   cp .env.example .env
   ```
4. Edit the `.env` file and paste your credentials:
   ```env
   BINANCE_API_KEY=your_api_key_here
   BINANCE_API_SECRET=your_api_secret_here
   BINANCE_BASE_URL=https://testnet.binancefuture.com
   ```

---

## CLI Usage

### Check Symbol Specifications
Query precision limits, lot sizes, tick sizes, and status of any contract:
```bash
python cli.py info --symbol BTCUSDT
```

### Place a Market Order
Executes immediately at the current market price:
```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a Limit Order
Placed on the order book at a specific entry price (uses Good Till Canceled/GTC under the hood):
```bash
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.05 --price 3500.00
```

### Place a Stop-Limit Order
Conditional limit order that gets placed only when the market hits a trigger (`stop-price`):
```bash
python cli.py order --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 99000.00 --stop-price 100000.00
```

### Force Mock Mode
You can explicitly force simulation mode even if you have API credentials loaded in your `.env`:
```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --mock
```

---

## Codebase Architecture

The application is structured logically to keep logic decoupled:

```
trading_bot/
├── bot/
│   ├── client.py        # Low-level REST client, HMAC signing, and mock router
│   ├── orders.py        # Order placement wrappers (Market, Limit, Stop-Limit)
│   ├── validators.py    # Client-side input parsing and validation rules
│   └── logging_config.py# Dual logging configuration (Console + Rotating File)
├── examples/            # Evidence of real testnet order execution responses
│   ├── market_order_response.json
│   └── limit_order_response.json
├── cli.py               # Typer/Rich CLI interface
├── logs/                # Local log directory (excluded from git)
├── .env.example         # Template for environment settings
├── .gitignore           # Safety filter for credentials and temp logs
└── requirements.txt     # Third-party packages (httpx, typer, rich, python-dotenv)
```

- **Authentication**: Done via HMAC-SHA256 signature generation inside `bot/client.py`. A `timestamp` and `recvWindow` are auto-injected.
- **Error Handling**: Custom exceptions (`AuthenticationError`, `BinanceAPIError`, and `NetworkError`) map raw exchange responses to developer-friendly warnings on the console. No stack traces are shown on user-level input errors.
- **Logging**: Configured via a rotating file handler (`logs/trading_bot.log`) capped at 5MB per file with up to 3 backups, ensuring long runs won't fill up your disk.

---

## Assumptions & Design Choices

1. **Direct REST vs Library**: We wrote a custom REST client using `httpx` rather than importing `python-binance`. This keeps the bot's size minimal, avoids bulky third-party abstraction, and lets you inspect exactly how signatures are calculated.
2. **One-Way Position Mode**: The order placement methods assume your Binance account is configured for One-Way position mode (default).
3. **Price/Quantity Precision**: The client checks inputs, but the exchange remains the final authority on lot size precision and minimum order values. Always run `python cli.py info --symbol <pair>` to check contract constraints.

---

## Testnet Evidence

The repository includes:
- [examples/market_order_response.json](file:///c:/Users/devsh/OneDrive/Projects/Trading%20Bot/examples/market_order_response.json)
- [examples/limit_order_response.json](file:///c:/Users/devsh/OneDrive/Projects/Trading%20Bot/examples/limit_order_response.json)

These files contain raw responses returned by Binance Futures USDT-M Testnet during successful order placement tests. Sensitive authentication data (API credentials, signatures, and account-specific identifiers) has been removed or redacted.

A mock mode is also provided to allow reviewers to run and evaluate the application without requiring Binance API credentials.


