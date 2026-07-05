# MCP server entry point.

import os
import sys

# Claude Desktop launches this file directly (e.g. `python app/server.py`),
# which puts only the `app/` folder on sys.path -- not the project root.
# Once tools import from `app.db` / `app.tools.*`, that import would fail
# without this. Same fix already used in scripts/seed_db.py.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

# Must run before importing app.db, which reads DATABASE_URL at import
# time. Same pattern as migrations/env.py and scripts/seed_db.py.
load_dotenv()

from mcp.server.fastmcp import FastMCP

from app.tools.business import get_business_info as _get_business_info
from app.tools.orders import create_order as _create_order
from app.tools.payments import generate_payment_link as _generate_payment_link
from app.tools.products import check_availability as _check_availability
from app.tools.products import list_products as _list_products

mcp = FastMCP(name="smallbiz-ops")

@mcp.tool()
def get_business_info(business_id: int) -> dict:
    """Returns a business's name, opening hours, address, and timezone.
    Call this when the customer asks about store hours, location, or
    general info about the business itself (not its products)."""
    return _get_business_info(business_id)


@mcp.tool()
def list_products(business_id: int, category: str | None = None) -> list[dict]:
    """Returns the active product catalog for a business, each with id,
    name, description, price, category, and stock_qty. Pass `category`
    (e.g. "Pizza", "Beverage") to filter; omit it to return everything.
    Call this when the customer asks what's available, browses the menu,
    or asks about a specific category of item."""
    return _list_products(business_id, category)


@mcp.tool()
def check_availability(business_id: int, product_id: int) -> dict:
    """Returns whether a single product is currently available to order,
    with its current stock_qty (null means stock is not tracked and the
    product is always available). Call this right before creating an order
    to confirm the item is in stock, or when the customer asks if a
    specific item is available. Get `product_id` from `list_products`."""
    return _check_availability(business_id, product_id)


@mcp.tool()
def create_order(business_id: int, customer_phone: str, items: list[dict]) -> dict:
    """Creates an order for a customer and returns order_id, total, status,
    and an itemized breakdown. `items` is a list of objects, each with
    `product_id` (int, from `list_products`) and `quantity` (int, default 1),
    e.g. [{"product_id": 3, "quantity": 2}]. Prices are read from the
    catalog server-side; stock is checked and decremented atomically, and
    the whole order fails if any item is unavailable or understocked.
    Call this only after the customer has confirmed what they want to buy.
    Payment is a separate step: pass the returned order_id to
    `generate_payment_link`."""
    return _create_order(business_id, customer_phone, items)


@mcp.tool()
def generate_payment_link(order_id: int) -> dict:
    """Generates payment instructions for an existing order. Pass the
    `order_id` returned by `create_order`. Returns order_id, payment_method,
    payment_link, total, and status. When `payment_method` is "pix",
    `payment_link` is a Pix "copia e cola" code for the exact order total:
    tell the customer to copy the whole code and paste it in their bank
    app's Pix area (it is also the exact content of a Pix QR code). When
    `payment_method` is "mercadopago", `payment_link` is a checkout URL to
    open in the browser. Safe to call again for the same order: it returns
    the same code/link instead of creating a new one. Call this right after
    `create_order`, or when the customer asks to pay or asks for the payment
    code again."""
    return _generate_payment_link(order_id)


if __name__ == "__main__":
    # transport="stdio" is FastMCP's default anyway; spelling it out here
    # documents the choice rather than leaving it implicit.
    mcp.run(transport="stdio")
