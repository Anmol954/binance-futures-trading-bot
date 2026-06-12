"""
Order placement logic.

This module acts as the *service layer* — it orchestrates validation,
client interaction, and result formatting so that the CLI layer stays
thin.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger
from .validators import validate_against_filters, validate_order_params

logger = get_logger(__name__)


# ------------------------------------------------------------------
# Result dataclass
# ------------------------------------------------------------------

@dataclass(frozen=True)
class OrderResult:
    """Structured representation of an order outcome."""

    success: bool
    order_id: Optional[int]
    symbol: str
    side: str
    order_type: str
    quantity: float
    status: str
    executed_qty: float
    avg_price: Optional[float]
    message: str
    raw_response: Dict[str, Any]

    @classmethod
    def from_response(
        cls,
        response: Dict[str, Any],
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
    ) -> "OrderResult":
        """Build an ``OrderResult`` from a Binance API response dict."""
        return cls(
            success=True,
            order_id=response.get("orderId"),
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            status=response.get("status", "UNKNOWN"),
            executed_qty=float(response.get("executedQty", 0)),
            avg_price=float(response.get("avgPrice", 0)) or None,
            message="Order placed successfully.",
            raw_response=response,
        )

    @classmethod
    def failure(
        cls,
        message: str,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
    ) -> "OrderResult":
        """Build a failure ``OrderResult`` without an API response."""
        return cls(
            success=False,
            order_id=None,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            status="FAILED",
            executed_qty=0.0,
            avg_price=None,
            message=message,
            raw_response={},
        )

    # ------------------------------------------------------------------
    # Human-readable summary
    # ------------------------------------------------------------------

    def summary(self) -> str:
        """Return a multi-line human-readable summary of the order."""
        lines = [
            "=" * 52,
            "  ORDER SUMMARY",
            "=" * 52,
            f"  Symbol      : {self.symbol}",
            f"  Side        : {self.side}",
            f"  Type        : {self.order_type}",
            f"  Quantity    : {self.quantity}",
        ]
        if self.order_id is not None:
            lines.append(f"  Order ID    : {self.order_id}")
        lines.append(f"  Status      : {self.status}")
        if self.executed_qty:
            lines.append(f"  Executed Qty: {self.executed_qty}")
        if self.avg_price:
            lines.append(f"  Avg Price   : {self.avg_price}")
        lines.append("-" * 52)
        lines.append(f"  Result      : {'SUCCESS' if self.success else 'FAILED'}")
        lines.append(f"  Message     : {self.message}")
        lines.append("=" * 52)
        return "\n".join(lines)


# ------------------------------------------------------------------
# Order service
# ------------------------------------------------------------------

class OrderService:
    """High-level interface for placing and querying Futures orders."""

    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
        apply_filters: bool = True,
    ) -> OrderResult:
        """Validate, optionally snap to exchange filters, and place an order.

        Parameters
        ----------
        apply_filters : bool
            When True (default), fetches exchange info and rounds
            quantity / price to the symbol's step sizes.
        """
        # 1. Validate user input
        try:
            symbol, side, order_type, quantity, price, stop_price, tif = (
                validate_order_params(
                    symbol, side, order_type, quantity,
                    price, stop_price, time_in_force,
                )
            )
        except ValueError as exc:
            logger.error("Input validation failed: %s", exc)
            return OrderResult.failure(
                message=f"Validation error: {exc}",
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
            )

        # 2. Optionally round quantity / price to exchange filters
        if apply_filters:
            try:
                symbol_info = self._client.get_symbol_info(symbol)
                if symbol_info is None:
                    logger.warning(
                        "Symbol %s not found in exchange info – skipping filter validation.",
                        symbol,
                    )
                else:
                    quantity, price = validate_against_filters(
                        quantity, price, symbol_info
                    )
            except ValueError as exc:
                logger.error("Exchange filter validation failed: %s", exc)
                return OrderResult.failure(
                    message=f"Filter validation error: {exc}",
                    symbol=symbol,
                    side=side,
                    order_type=order_type,
                    quantity=quantity,
                )
            except Exception as exc:
                logger.error("Unexpected error during filter validation: %s", exc)
                return OrderResult.failure(
                    message=f"Filter validation error: {exc}",
                    symbol=symbol,
                    side=side,
                    order_type=order_type,
                    quantity=quantity,
                )

        # 3. Place the order via the client
        try:
            response = self._client.place_order(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
                time_in_force=tif,
            )
            result = OrderResult.from_response(
                response=response,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
            )
            logger.info(
                "Order placed – orderId=%s status=%s executedQty=%s avgPrice=%s",
                result.order_id,
                result.status,
                result.executed_qty,
                result.avg_price,
            )
            return result
        except Exception as exc:
            logger.error("Failed to place order: %s", exc)
            return OrderResult.failure(
                message=f"Order placement failed: {exc}",
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
            )

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query an existing order by its ID."""
        return self._client.get_order(symbol, order_id)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        return self._client.cancel_order(symbol, order_id)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """List all open orders, optionally filtered by symbol."""
        return self._client.get_open_orders(symbol)