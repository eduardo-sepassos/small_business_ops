from decimal import Decimal

from app.db import SessionLocal
from app.models import Order, Product


def create_order(business_id: int, customer_phone: str, items: list[dict]) -> dict:
    if not items:
        raise ValueError("Order must contain at least one item")
    if not customer_phone or not customer_phone.strip():
        raise ValueError("customer_phone is required")

    session = SessionLocal()
    try:
        order_items = []
        total = Decimal("0.00")

        for item in items:
            try:
                product_id = int(item["product_id"])
                quantity = int(item.get("quantity", 1))
            except (KeyError, TypeError, ValueError):
                raise ValueError(
                    "Each item must be an object with an integer `product_id` "
                    "and an optional integer `quantity` (default 1)"
                )
            if quantity < 1:
                raise ValueError(f"Quantity for product {product_id} must be at least 1")

            # Lock the row so concurrent orders can't both pass the stock
            # check and oversell the same units.
            product = (
                session.query(Product)
                .filter(Product.id == product_id, Product.business_id == business_id)
                .with_for_update()
                .one_or_none()
            )
            if product is None:
                raise ValueError(
                    f"No product found with id {product_id} for business {business_id}"
                )
            if not product.active:
                raise ValueError(f"Product '{product.name}' is not currently available")
            if product.stock_qty is not None:
                if product.stock_qty < quantity:
                    raise ValueError(
                        f"Insufficient stock for '{product.name}': "
                        f"requested {quantity}, only {product.stock_qty} left"
                    )
                product.stock_qty -= quantity

            line_total = product.price * quantity
            total += line_total
            # Snapshot name and price so the order stays accurate even if
            # the catalog changes later.
            order_items.append(
                {
                    "product_id": product.id,
                    "name": product.name,
                    "unit_price": float(product.price),
                    "quantity": quantity,
                    "line_total": float(line_total),
                }
            )

        order = Order(
            business_id=business_id,
            customer_phone=customer_phone.strip(),
            items=order_items,
            total=total,
        )
        session.add(order)
        session.commit()

        return {
            "order_id": order.id,
            "total": float(order.total),
            "status": order.status,
            "items": order_items,
        }
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
