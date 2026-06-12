"""
Input validation utilities for the trading bot CLI.

All validators raise ``ValueError`` with a human-readable message when
validation fails, making them safe to use directly inside CLI callbacks.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

from .logging_config import get_logger

logger = get_logger(__name__)

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}
VALID_TIFS = {"GTC", "IOC", "FOK"}

# Binance Futures symbol pattern: 1-2 uppercase base + uppercase USDT/USDC/BTC…
_SYMBOL_RE = re.compile(r"^[A-Z]{1,20}USDT$")


# ------------------------------------------------------------------
# Symbol
# ------------------------------------------------------------------

def validate_symbol(symbol: str) -> str:
    """Check that *symbol* matches the expected Binance pattern.

    Returns the upper-cased symbol on success.
    """
    symbol = symbol.strip().upper()
    if not _SYMBOL_RE.match(symbol):
        raise ValueError(
            f"Invalid symbol '{symbol}'. Expected format like 'BTCUSDT' "
            "(uppercase letters, ending in USDT)."
        )
    return symbol


# ------------------------------------------------------------------
# Side
# ------------------------------------------------------------------

def validate_side(side: str) -> str:
    """Ensure *side* is one of BUY / SELL (case-insensitive)."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


# ------------------------------------------------------------------
# Order type
# ------------------------------------------------------------------

def validate_order_type(order_type: str) -> str:
    """Ensure *order_type* is one of the supported types."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. Must be one of: "
            f"{', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


# ------------------------------------------------------------------
# Quantity
# ------------------------------------------------------------------

def validate_quantity(quantity: float) -> float:
    """Ensure *quantity* is a positive number."""
    if quantity <= 0:
        raise ValueError(f"Quantity must be a positive number, got {quantity}.")
    return quantity


# ------------------------------------------------------------------
# Price
# ------------------------------------------------------------------

def validate_price(price: float) -> float:
    """Ensure *price* is a positive number."""
    if price <= 0:
        raise ValueError(f"Price must be a positive number, got {price}.")
    return price


# ------------------------------------------------------------------
# Time-in-force
# ------------------------------------------------------------------

def validate_time_in_force(tif: str) -> str:
    """Validate time-in-force value."""
    tif = tif.strip().upper()
    if tif not in VALID_TIFS:
        raise ValueError(
            f"Invalid timeInForce '{tif}'. Must be one of: {', '.join(sorted(VALID_TIFS))}."
        )
    return tif


# ------------------------------------------------------------------
# Composite validator
# ------------------------------------------------------------------

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
    time_in_force: str = "GTC",
) -> Tuple[str, str, str, float, Optional[float], Optional[float], str]:
    """Run all validations together and return cleaned / normalised values.

    This is the single entry-point that the CLI layer should call.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    order_type = validate_order_type(order_type)
    quantity = validate_quantity(quantity)
    time_in_force = validate_time_in_force(time_in_force)

    if price is not None:
        price = validate_price(price)

    if stop_price is not None:
        stop_price = validate_price(stop_price)

    # Conditional requirements
    if order_type == "LIMIT" and price is None:
        raise ValueError("LIMIT orders require a --price value.")

    if order_type == "STOP_MARKET" and stop_price is None:
        raise ValueError("STOP_MARKET orders require a --stop-price value.")

    if order_type == "MARKET" and price is not None:
        logger.warning(
            "Price was provided for a MARKET order — it will be ignored by Binance."
        )

    if order_type == "STOP_MARKET" and price is not None:
        logger.warning(
            "Price was provided for a STOP_MARKET order — it will be ignored."
        )

    logger.debug(
        "Validation passed: %s %s %s qty=%s price=%s stopPrice=%s tif=%s",
        side, order_type, symbol, quantity, price, stop_price, time_in_force,
    )

    return symbol, side, order_type, quantity, price, stop_price, time_in_force


# ------------------------------------------------------------------
# Binance exchange-info validation (quantity / price step)
# ------------------------------------------------------------------

def validate_against_filters(
    quantity: float,
    price: Optional[float],
    symbol_info: dict,
) -> Tuple[float, Optional[float]]:
    """Round *quantity* and *price* to comply with symbol LOT_SIZE and
    PRICE_FILTER step sizes from exchange info.

    Uses ``decimal`` arithmetic to derive the correct number of decimal
    places from the step/tick size string (avoids floating-point drift).

    Returns the (possibly rounded) quantity and price.
    """
    from decimal import Decimal, ROUND_DOWN

    def _precision_from_step(step_str: str) -> int:
        """Return the number of decimal places implied by *step_str*."""
        d = Decimal(step_str).normalize()
        sign, digits, exp = d.as_tuple()
        if exp >= 0:
            return 0
        return -exp

    raw_qty = float(quantity)

    lot_step: Optional[str] = None
    tick_size: Optional[str] = None
    min_qty: Optional[float] = None
    min_notional: Optional[float] = None

    for f in symbol_info.get("filters", []):
        ft = f["filterType"]
        if ft == "LOT_SIZE":
            lot_step = f["stepSize"]
            min_qty = float(f["minQty"])
        elif ft == "PRICE_FILTER":
            tick_size = f["tickSize"]
        elif ft == "MIN_NOTIONAL":
            min_notional = float(f.get("minNotional", f.get("notional", 0)))

    # ── Quantity rounding ──────────────────────────────────────────────
    if lot_step:
        qty_prec = _precision_from_step(lot_step)
        quantity = round(raw_qty, qty_prec)
        logger.debug(
            "Quantity rounded to %s (LOT_SIZE step=%s)", quantity, lot_step
        )
        if min_qty is not None and quantity < min_qty:
            raise ValueError(
                f"Quantity {quantity} is below the minimum lot size {min_qty}."
            )

    # ── Price rounding ─────────────────────────────────────────────────
    if tick_size and price is not None:
        price_prec = _precision_from_step(tick_size)
        price = round(float(price), price_prec)
        logger.debug(
            "Price rounded to %s (PRICE_FILTER tick=%s)", price, tick_size
        )

    # ── Minimum notional ───────────────────────────────────────────────
    if min_notional is not None and price is not None:
        notional = price * quantity
        if notional < min_notional:
            raise ValueError(
                f"Order notional ({notional:.4f} USDT) is below the minimum "
                f"{min_notional} USDT."
            )

    return quantity, price