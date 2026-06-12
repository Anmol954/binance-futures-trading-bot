"""
trading_bot.bot — Binance Futures Testnet Trading Bot library.
"""

from .client import BinanceFuturesClient
from .logging_config import get_logger, setup_logging
from .orders import OrderResult, OrderService
from .validators import (
    validate_against_filters,
    validate_order_params,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
    validate_time_in_force,
)

__all__ = [
    "BinanceFuturesClient",
    "OrderResult",
    "OrderService",
    "get_logger",
    "setup_logging",
    "validate_against_filters",
    "validate_order_params",
    "validate_order_type",
    "validate_price",
    "validate_quantity",
    "validate_side",
    "validate_symbol",
    "validate_time_in_force",
]