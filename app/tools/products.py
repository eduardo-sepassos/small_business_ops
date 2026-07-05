from app.db import SessionLocal
from app.models import Product


def list_products(business_id: int, category: str | None = None) -> list[dict]:
    session = SessionLocal()
    try:
        query = session.query(Product).filter(
            Product.business_id == business_id,
            Product.active.is_(True),
        )
        if category:
            query = query.filter(Product.category == category)

        return [
            {
                "id": product.id,
                "name": product.name,
                "description": product.description,
                "price": float(product.price),
                "category": product.category,
                "stock_qty": product.stock_qty,
            }
            for product in query.order_by(Product.name).all()
        ]
    finally:
        session.close()


def check_availability(business_id: int, product_id: int) -> dict:
    session = SessionLocal()
    try:
        product = (
            session.query(Product)
            .filter(Product.id == product_id, Product.business_id == business_id)
            .one_or_none()
        )
        if product is None:
            raise ValueError(
                f"No product found with id {product_id} for business {business_id}"
            )

        if not product.active:
            available = False
        elif product.stock_qty is None:
            # stock_qty is nullable by design: NULL means the business does
            # not track stock for this product, so it is always available.
            available = True
        else:
            available = product.stock_qty > 0

        return {
            "product_id": product.id,
            "name": product.name,
            "available": available,
            "stock_qty": product.stock_qty,
        }
    finally:
        session.close()
