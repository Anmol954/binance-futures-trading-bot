"""
CLI entry-point for the Binance Futures Testnet Trading Bot.

Uses **Typer** for argument parsing and **rich** for enhanced terminal
output (panels, tables, prompts).  Supports two interaction modes:

1. **Direct mode** — pass all parameters as CLI arguments:
   ``python cli.py order BTCUSDT BUY MARKET 0.001``
2. **Interactive mode** — launch a guided menu:
   ``python cli.py --interactive``

Bonus feature: Enhanced CLI UX with menus, prompts, and validation messages.
"""

from __future__ import annotations

import sys
from typing import List, Optional

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, FloatPrompt, IntPrompt, Prompt
from rich.table import Table

# Load .env before anything else so credentials are available
load_dotenv()

from bot.client import BinanceFuturesClient
from bot.logging_config import get_logger, setup_logging
from bot.orders import OrderService

logger = get_logger(__name__)

# ------------------------------------------------------------------
# Typer app & rich console
# ------------------------------------------------------------------

app = typer.Typer(
    name="trading-bot",
    help="Binance Futures Testnet Trading Bot — place orders from the CLI.",
    no_args_is_help=False,
    add_completion=False,
)
console = Console()

ORDER_TYPES = ["MARKET", "LIMIT", "STOP_MARKET"]
SIDES = ["BUY", "SELL"]
TIFS = ["GTC", "IOC", "FOK"]


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _get_client() -> BinanceFuturesClient:
    """Create a client or exit with a friendly error."""
    try:
        client = BinanceFuturesClient()
        return client
    except ValueError as exc:
        console.print(f"\n[bold red]Configuration error:[/bold red] {exc}")
        console.print(
            "\nHint: create a [cyan].env[/cyan] file in the project root:\n"
            "  [dim]BINANCE_TESTNET_API_KEY=your_key_here\n"
            "  BINANCE_TESTNET_API_SECRET=your_secret_here[/dim]"
        )
        sys.exit(1)
    except Exception as exc:
        console.print(f"\n[bold red]Unexpected error:[/bold red] {exc}")
        sys.exit(1)


def _get_order_service(client: BinanceFuturesClient) -> OrderService:
    return OrderService(client)


def _print_order_result(result) -> None:
    """Render an OrderResult as a rich panel."""
    from bot.orders import OrderResult

    if not isinstance(result, OrderResult):
        console.print(result)
        return

    if result.success:
        style = "bold green"
        title = "Order Placed Successfully"
    else:
        style = "bold red"
        title = "Order Failed"

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Key", style="bold cyan", no_wrap=True)
    table.add_column("Value")

    table.add_row("Symbol", result.symbol)
    table.add_row("Side", result.side)
    table.add_row("Type", result.order_type)
    table.add_row("Quantity", str(result.quantity))
    if result.order_id is not None:
        table.add_row("Order ID", str(result.order_id))
    table.add_row("Status", result.status)
    if result.executed_qty:
        table.add_row("Executed Qty", str(result.executed_qty))
    if result.avg_price:
        table.add_row("Avg Price", str(result.avg_price))
    table.add_row("Message", result.message)

    console.print()
    console.print(Panel(table, title=f"[{style}]{title}[/{style}]", border_style="green" if result.success else "red"))


# ------------------------------------------------------------------
# Commands
# ------------------------------------------------------------------

@app.command()
def order(
    symbol: str = typer.Argument(..., help="Trading pair, e.g. BTCUSDT"),
    side: str = typer.Argument(..., help="BUY or SELL"),
    order_type: str = typer.Argument(..., help="MARKET, LIMIT, or STOP_MARKET"),
    quantity: float = typer.Argument(..., help="Order quantity (base asset)"),
    price: Optional[float] = typer.Option(
        None, "--price", "-p", help="Limit price (required for LIMIT orders)",
    ),
    stop_price: Optional[float] = typer.Option(
        None, "--stop-price", "-sp", help="Stop price (required for STOP_MARKET orders)",
    ),
    time_in_force: str = typer.Option(
        "GTC", "--tif", help="Time in force: GTC, IOC, or FOK",
    ),
    no_filter: bool = typer.Option(
        False, "--no-filter", help="Skip exchange filter validation (quantity/price rounding)",
    ),
) -> None:
    """Place an order on Binance Futures Testnet."""
    client = _get_client()
    service = _get_order_service(client)

    # --- Request summary ---
    console.print()
    console.print(Panel(
        f"[bold]Placing order...[/bold]\n"
        f"  Symbol       : {symbol.upper()}\n"
        f"  Side         : {side.upper()}\n"
        f"  Type         : {order_type.upper()}\n"
        f"  Quantity     : {quantity}\n"
        f"  Price        : {price or 'N/A (market)'}\n"
        f"  Stop Price   : {stop_price or 'N/A'}\n"
        f"  Time in Force: {time_in_force.upper()}",
        title="[cyan]Order Request[/cyan]",
        border_style="cyan",
    ))

    result = service.place_order(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=time_in_force,
        apply_filters=not no_filter,
    )
    _print_order_result(result)


@app.command()
def status(
    symbol: Optional[str] = typer.Argument(None, help="Filter by symbol (optional)"),
) -> None:
    """Show open orders and account balance."""
    client = _get_client()
    service = _get_order_service(client)

    # Account balance
    try:
        balance = client.get_balance("USDT")
        if balance:
            console.print()
            console.print(Panel(
                f"  Wallet Balance : {balance.get('walletBalance', 'N/A')} USDT\n"
                f"  Unrealized PnL : {balance.get('unrealizedProfit', 'N/A')} USDT\n"
                f"  Available      : {balance.get('availableBalance', 'N/A')} USDT",
                title="[cyan]Account Balance (USDT)[/cyan]",
                border_style="cyan",
            ))
    except Exception as exc:
        console.print(f"[yellow]Could not fetch balance: {exc}[/yellow]")

    # Open orders
    try:
        orders = service.get_open_orders(symbol=symbol)
        if not orders:
            console.print("\n[dim]No open orders found.[/dim]")
            return

        table = Table(title="Open Orders")
        table.add_column("Symbol", style="bold")
        table.add_column("Side", style="green")
        table.add_column("Type")
        table.add_column("Qty")
        table.add_column("Price")
        table.add_column("Status")
        table.add_column("Order ID", style="dim")

        for o in orders:
            table.add_row(
                o.get("symbol", ""),
                o.get("side", ""),
                o.get("type", ""),
                o.get("origQty", ""),
                o.get("price", "MARKET"),
                o.get("status", ""),
                str(o.get("orderId", "")),
            )

        console.print(table)
    except Exception as exc:
        console.print(f"[yellow]Could not fetch open orders: {exc}[/yellow]")


@app.command()
def cancel(
    symbol: str = typer.Argument(..., help="Trading pair"),
    order_id: int = typer.Argument(..., help="Order ID to cancel"),
) -> None:
    """Cancel an open order."""
    client = _get_client()
    service = _get_order_service(client)

    try:
        resp = service.cancel_order(symbol=symbol.upper(), order_id=order_id)
        console.print()
        console.print(Panel(
            f"  Order {resp.get('orderId')} cancelled successfully.\n"
            f"  Status: {resp.get('status')}",
            title="[green]Order Cancelled[/green]",
            border_style="green",
        ))
    except Exception as exc:
        console.print(f"\n[bold red]Cancel failed:[/bold red] {exc}")


@app.command()
def price(symbol: str = typer.Argument(..., help="Trading pair, e.g. BTCUSDT")) -> None:
    """Get the latest price for a symbol."""
    client = _get_client()
    try:
        p = client.get_price(symbol.upper())
        console.print(f"\n  {symbol.upper()} = [bold green]{p} USDT[/bold green]\n")
    except Exception as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")


@app.command()
def test() -> None:
    """Test connectivity to Binance Futures Testnet."""
    client = _get_client()
    ok = client.test_connectivity()
    if ok:
        console.print("\n[bold green]Connection successful![/bold green] API is reachable.\n")
    else:
        console.print("\n[bold red]Connection failed.[/bold red] Check your network and credentials.\n")


# ------------------------------------------------------------------
# Interactive mode (bonus)
# ------------------------------------------------------------------

def _interactive_order(client: BinanceFuturesClient) -> None:
    """Walk the user through placing an order with rich prompts."""
    service = _get_order_service(client)

    console.print()
    console.print(Panel(
        "[bold]Place a New Order[/bold]\n"
        "Fill in the fields below. Press Enter to accept defaults where shown.",
        title="[cyan]New Order[/cyan]",
        border_style="cyan",
    ))

    symbol = Prompt.ask("[cyan]Symbol[/cyan]", default="BTCUSDT").strip().upper()

    side_choice = Prompt.ask(
        "[cyan]Side[/cyan]",
        choices=SIDES,
        default="BUY",
    )

    type_choice = Prompt.ask(
        "[cyan]Order type[/cyan]",
        choices=ORDER_TYPES,
        default="MARKET",
    )

    quantity = FloatPrompt.ask("[cyan]Quantity[/cyan]")

    order_price = None
    if type_choice == "LIMIT":
        order_price = FloatPrompt.ask("[cyan]Limit price[/cyan]")

    stop_price_val = None
    if type_choice == "STOP_MARKET":
        stop_price_val = FloatPrompt.ask("[cyan]Stop price[/cyan]")

    tif = "GTC"
    if type_choice == "LIMIT":
        tif = Prompt.ask("[cyan]Time in force[/cyan]", choices=TIFS, default="GTC")

    result = service.place_order(
        symbol=symbol,
        side=side_choice,
        order_type=type_choice,
        quantity=quantity,
        price=order_price,
        stop_price=stop_price_val,
        time_in_force=tif,
    )
    _print_order_result(result)


def _interactive_menu(client: BinanceFuturesClient) -> None:
    """Main interactive loop."""
    while True:
        console.print()
        console.print(Panel(
            "[bold cyan]Binance Futures Testnet — Trading Bot[/bold cyan]",
            subtitle="Main Menu",
            border_style="cyan",
        ))
        console.print(
            "  [1]  Place an order\n"
            "  [2]  View account status\n"
            "  [3]  Get latest price\n"
            "  [4]  Test connectivity\n"
            "  [0]  Exit"
        )
        choice = Prompt.ask("\n[cyan]Select an option[/cyan]", default="0")

        if choice == "1":
            _interactive_order(client)
        elif choice == "2":
            sym = Prompt.ask("[cyan]Filter by symbol (Enter to skip)[/cyan]", default="")
            sym = sym.strip() or None
            # Re-use the status command logic
            service = _get_order_service(client)
            try:
                balance = client.get_balance("USDT")
                if balance:
                    console.print(Panel(
                        f"  Wallet Balance : {balance.get('walletBalance', 'N/A')} USDT\n"
                        f"  Unrealized PnL : {balance.get('unrealizedProfit', 'N/A')} USDT",
                        title="[cyan]Account Balance (USDT)[/cyan]",
                        border_style="cyan",
                    ))
            except Exception as exc:
                console.print(f"[yellow]Could not fetch balance: {exc}[/yellow]")

            orders = service.get_open_orders(symbol=sym)
            if not orders:
                console.print("[dim]No open orders found.[/dim]")
            else:
                table = Table(title="Open Orders")
                table.add_column("Symbol", style="bold")
                table.add_column("Side", style="green")
                table.add_column("Type")
                table.add_column("Qty")
                table.add_column("Price")
                table.add_column("Order ID", style="dim")
                for o in orders:
                    table.add_row(
                        o.get("symbol", ""),
                        o.get("side", ""),
                        o.get("type", ""),
                        o.get("origQty", ""),
                        o.get("price", "MARKET"),
                        str(o.get("orderId", "")),
                    )
                console.print(table)

        elif choice == "3":
            sym = Prompt.ask("[cyan]Symbol[/cyan]", default="BTCUSDT").strip().upper()
            try:
                p = client.get_price(sym)
                console.print(f"\n  {sym} = [bold green]{p} USDT[/bold green]\n")
            except Exception as exc:
                console.print(f"[bold red]Error:[/bold red] {exc}")

        elif choice == "4":
            ok = client.test_connectivity()
            if ok:
                console.print("[bold green]Connection successful![/bold green]")
            else:
                console.print("[bold red]Connection failed.[/bold red]")

        elif choice == "0":
            console.print("\n[dim]Goodbye![/dim]\n")
            break
        else:
            console.print("[yellow]Invalid option. Please try again.[/yellow]")

        if choice != "0":
            if not Confirm.ask("\n[dim]Continue?[/dim]", default=True):
                console.print("\n[dim]Goodbye![/dim]\n")
                break


@app.callback(invoke_without_command=True)
def main(
    interactive: bool = typer.Option(
        False, "--interactive", "-i", help="Launch interactive menu mode",
    ),
    ctx: typer.Context = typer.Context,
) -> None:
    """Binance Futures Testnet Trading Bot."""
    # If --interactive or no subcommand was given, enter interactive mode
    if ctx.invoked_subcommand is None:
        if interactive:
            client = _get_client()
            _interactive_menu(client)
        else:
            console.print(
                "[dim]No command specified. Run with --interactive for menu mode, "
                "or use --help for available commands.[/dim]"
            )


if __name__ == "__main__":
    app()