"""
Binance Futures Testnet API Client Wrapper.

Provides a thin, reusable wrapper around the Binance Futures Testnet
(USDT-M) API. All HTTP communication is handled through the
`python-binance` library with automatic request signing.

Credentials are read from environment variables or a .env file
loaded at import time.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

from binance.client import Client
from binance.exceptions import BinanceAPIException

from .logging_config import get_logger

logger = get_logger(__name__)

TESTNET_BASE_URL = "https://testnet.binancefuture.com"


class BinanceFuturesClient:
    """Wrapper around the python-binance Futures Testnet client.

    Usage::

        client = BinanceFuturesClient()
        account = client.get_account()
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
    ) -> None:
        key = api_key or os.getenv("BINANCE_TESTNET_API_KEY")
        secret = api_secret or os.getenv("BINANCE_TESTNET_API_SECRET")

        if not key or not secret:
            raise ValueError(
                "Binance Testnet API credentials are required.  "
                "Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET "
                "environment variables, or pass them explicitly."
            )

        self._client = Client(key, secret, testnet=True)
        # Override the base URL so every futures call hits the correct testnet endpoint.
        self._client.FUTURES_URL = TESTNET_BASE_URL + "/fapi"
        self._client.FUTURES_TESTNET_URL = TESTNET_BASE_URL + "/fapi"
        logger.info("BinanceFuturesClient initialised (testnet mode) – base_url=%s", TESTNET_BASE_URL)

    # ------------------------------------------------------------------
    # Account helpers
    # ------------------------------------------------------------------

    def test_connectivity(self) -> bool:
        """Ping the API to verify connectivity.  Returns True on success."""
        try:
            self._client.futures_ping()
            logger.info("API connectivity test succeeded")
            return True
        except BinanceAPIException as exc:
            logger.error("API connectivity test failed: %s", exc)
            return False

    def get_account(self) -> Dict[str, Any]:
        """Return the Futures account snapshot (balances, positions, etc.)."""
        logger.debug("Fetching Futures account info")
        resp = self._client.futures_account()
        logger.debug("Account response received – totalWalletBalance=%s",
                      resp.get("totalWalletBalance"))
        return resp

    def get_balance(self, asset: str = "USDT") -> Dict[str, Any]:
        """Return the balance entry for *asset* from the Futures account."""
        for entry in self.get_account().get("assets", []):
            if entry["asset"] == asset:
                return entry
        return {}

    # ------------------------------------------------------------------
    # Symbol / exchange info helpers
    # ------------------------------------------------------------------

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return exchange trading rules and symbol information."""
        logger.debug("Fetching exchange info")
        return self._client.futures_exchange_info()

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Return trading rules for a single *symbol*, or None."""
        info = self.get_exchange_info()
        for s in info.get("symbols", []):
            if s["symbol"] == symbol:
                return s
        return None

    def get_price(self, symbol: str) -> float:
        """Return the latest mark price for *symbol*."""
        logger.debug("Fetching latest price for %s", symbol)
        price = self._client.futures_symbol_ticker(symbol=symbol)
        return float(price["price"])

    # ------------------------------------------------------------------
    # Order placement (raw)
    # ------------------------------------------------------------------

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Place a Futures order and return the raw API response.

        Parameters
        ----------
        symbol : str
            Trading pair, e.g. ``"BTCUSDT"``.
        side : str
            ``"BUY"`` or ``"SELL"``.
        order_type : str
            ``"MARKET"``, ``"LIMIT"``, or ``"STOP_MARKET"``.
        quantity : float
            Order quantity in base asset units.
        price : float, optional
            Required for ``LIMIT`` orders.
        stop_price : float, optional
            Required for ``STOP_MARKET`` orders.
        time_in_force : str
            ``"GTC"`` (default), ``"IOC"``, ``"FOK"``.
        **kwargs
            Forwarded to the underlying client call.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if price is not None:
            params["price"] = price
        if stop_price is not None:
            params["stopPrice"] = stop_price
        if order_type == "LIMIT":
            params["timeInForce"] = time_in_force

        params.update(kwargs)

        logger.info(
            "Placing %s %s order – symbol=%s qty=%s price=%s stopPrice=%s",
            side, order_type, symbol, quantity, price, stop_price,
        )

        try:
            response = self._client.futures_create_order(**params)
            logger.info(
                "Order placed successfully – orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return response
        except BinanceAPIException as exc:
            logger.error(
                "API error while placing order: code=%s message=%s",
                exc.code,
                exc.message,
            )
            raise
        except Exception as exc:
            logger.error("Unexpected error placing order: %s", exc, exc_info=True)
            raise

    # ------------------------------------------------------------------
    # Order queries
    # ------------------------------------------------------------------

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query a single order by *order_id*."""
        logger.debug("Querying order – symbol=%s orderId=%s", symbol, order_id)
        return self._client.futures_get_order(symbol=symbol, orderId=order_id)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        logger.info("Cancelling order – symbol=%s orderId=%s", symbol, order_id)
        return self._client.futures_cancel_order(symbol=symbol, orderId=order_id)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return all open orders, optionally filtered by *symbol*."""
        logger.debug("Fetching open orders – symbol=%s", symbol)
        return self._client.futures_get_open_orders(symbol=symbol)