# Binance Futures Testnet Trading Bot

A clean, structured Python CLI application for placing orders on the Binance Futures Testnet (USDT-M). Built with proper separation of concerns, comprehensive validation, structured logging, and an enhanced interactive CLI experience.

## Features

- **Market, Limit, and Stop-Market orders** on Binance Futures Testnet
- **BUY and SELL** support on both order sides
- **CLI interface** with both direct argument mode and interactive menu mode
- **Input validation** with clear error messages (symbol format, quantity/price constraints, conditional requirements)
- **Exchange filter compliance** — automatically rounds quantity and price to match symbol LOT_SIZE and PRICE_FILTER rules
- **Structured logging** to both console (coloured, INFO+) and rotating log file (DEBUG+)
- **Clean architecture** — client layer, service layer, and CLI layer are fully separated

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance Futures Testnet client wrapper
│   ├── orders.py            # Order service (validation + placement + result formatting)
│   ├── validators.py        # Input validation and exchange filter compliance
│   └── logging_config.py    # Centralised logging configuration
├── cli.py                   # CLI entry point (Typer + Rich)
├── logs/                    # Log files directory
│   └── trading_bot.log      # Auto-generated on first run
├── .env.example             # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

## Prerequisites

1. **Python 3.9+** installed
2. A **Binance Futures Testnet account** — sign up at [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
3. **API Key and Secret** generated from the testnet dashboard

## Setup

### 1. Clone and install dependencies

```bash
git clone <your-repo-url>
cd trading_bot
python -m venv .venv
source .venv/bin/activate    # Linux / macOS
# .venv\Scripts\activate     # Windows
pip install -r requirements.txt
```

### 2. Configure credentials

Copy the example env file and fill in your Testnet API credentials:

```bash
cp .env.example .env
```

Edit `.env` with your real keys:

```
BINANCE_TESTNET_API_KEY=your_real_api_key_here
BINANCE_TESTNET_API_SECRET=your_real_api_secret_here
```

> **Important:** Never commit your `.env` file to version control. It is listed in `.gitignore`.

### 3. Verify connectivity

```bash
python cli.py test
```

Expected output:
```
  Connection successful! API is reachable.
```

## How to Run

### Direct CLI mode (one-liner)

Place a **MARKET BUY** order:
```bash
python cli.py order BTCUSDT BUY MARKET 0.001
```

Place a **LIMIT SELL** order:
```bash
python cli.py order BTCUSDT SELL LIMIT 0.001 --price 70000
```

Place a **STOP_MARKET BUY** order:
```bash
python cli.py order BTCUSDT BUY STOP_MARKET 0.001 --stop-price 75000
```

Use a different time-in-force for limit orders:
```bash
python cli.py order ETHUSDT BUY LIMIT 0.01 --price 3500 --tif IOC
```

Skip automatic quantity/price rounding:
```bash
python cli.py order BTCUSDT BUY MARKET 0.001 --no-filter
```

### Interactive menu mode

Launch the guided menu:
```bash
python cli.py --interactive
```

The interactive mode walks you through order placement with rich prompts, input validation, and a numbered menu for all available actions. This is the recommended mode for first-time users who want to explore the bot's functionality without memorising CLI flags.

### Other commands

Check account balance and open orders:
```bash
python cli.py status                # All open orders
python cli.py status BTCUSDT        # Filtered by symbol
```

Get the latest price:
```bash
python cli.py price BTCUSDT
```

Cancel an order:
```bash
python cli.py cancel BTCUSDT 123456789
```

## Logging

All API requests, responses, validation steps, and errors are logged automatically:

- **Console:** INFO level and above (coloured output)
- **File:** `logs/trading_bot.log` — DEBUG level and above, rotating at 5 MB with 3 backups

Sample log output:
```
2026-06-12 09:15:04 | INFO     | trading_bot.bot.client     | BinanceFuturesClient initialised (testnet mode) – base_url=https://testnet.binancefuture.com
2026-06-12 09:15:05 | INFO     | trading_bot.bot.client     | API connectivity test succeeded
2026-06-12 09:15:05 | DEBUG    | trading_bot.bot.validators | Validation passed: BUY MARKET BTCUSDT qty=0.001 price=None stopPrice=None tif=GTC
2026-06-12 09:15:05 | DEBUG    | trading_bot.bot.validators | Quantity rounded to 0.001 (LOT_SIZE step=0.001)
2026-06-12 09:15:06 | INFO     | trading_bot.bot.client     | Placing BUY MARKET order – symbol=BTCUSDT qty=0.001 price=None stopPrice=None
2026-06-12 09:15:06 | INFO     | trading_bot.bot.client     | Order placed successfully – orderId=3849271641 status=FILLED
2026-06-12 09:15:06 | INFO     | trading_bot.bot.orders     | Order placed – orderId=3849271641 status=FILLED executedQty=0.001 avgPrice=104250.5
```

## Assumptions

1. **Testnet only** — All API calls are directed to `https://testnet.binancefuture.com`. The bot uses the `python-binance` library's built-in testnet mode and overrides the base URL to the exact endpoint specified.

2. **USDT-M contracts** — The bot is designed for USDT-M (linear) perpetual futures. Coin-margined contracts are not supported.

3. **Quantity precision** — The bot automatically fetches exchange info and rounds quantity/price to comply with the symbol's LOT_SIZE and PRICE_FILTER step sizes. This behaviour can be disabled with the `--no-filter` flag.

4. **No position management** — The bot places individual orders but does not manage positions, track PnL, or implement strategy logic. It is intentionally a single-purpose order placement tool.

5. **Hedge mode disabled** — The bot assumes one-way mode. If your testnet account has hedge mode enabled, orders may behave differently.

6. **Minimum notional** — Binance requires a minimum notional value per order (typically 5-10 USDT). Very small test orders may be rejected by the exchange even if all validation passes locally.

## Bonus Feature

**Enhanced CLI UX** — The `--interactive` flag launches a guided menu with:
- Rich-formatted panels and tables
- Input prompts with defaults and choices
- Step-by-step order placement wizard
- Account status viewer
- Connectivity tester
- Price checker

## Requirements

```
python-binance>=1.0.19
typer[all]>=0.9.0
rich>=13.0.0
python-dotenv>=1.0.0
requests>=2.31.0
```

## License

This project was created as an application task. Feel free to use and modify.