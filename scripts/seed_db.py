import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from app.db import SessionLocal
from app.models import Business, Product

DEMO_BUSINESS_NAME = "Bella Napoli Pizzeria"

PRODUCTS = [
    {
        "name": "Margherita Pizza",
        "description": "Tomato sauce, mozzarella, and basil",
        "price": Decimal("45.00"),
        "category": "Pizza",
        "stock_qty": None,
        "active": True,
    },
    {
        "name": "Smoked Sausage Pizza",
        "description": "Tomato sauce, mozzarella, and sliced smoked sausage",
        "price": Decimal("48.00"),
        "category": "Pizza",
        "stock_qty": None,
        "active": True,
    },
    {
        "name": "Four Cheese Pizza",
        "description": "Mozzarella, provolone, parmesan, and gorgonzola",
        "price": Decimal("55.00"),
        "category": "Pizza",
        "stock_qty": None,
        "active": True,
    },
    {
        "name": "Pepperoni Pizza",
        "description": "Tomato sauce, mozzarella, and pepperoni",
        "price": Decimal("52.00"),
        "category": "Pizza",
        "stock_qty": None,
        "active": True,
    },
    {
        "name": "Canned Soda",
        "description": "350ml can",
        "price": Decimal("6.00"),
        "category": "Beverage",
        "stock_qty": 100,
        "active": True,
    },
]


def seed() -> None:
    session = SessionLocal()
    try:
        business = session.query(Business).filter_by(name=DEMO_BUSINESS_NAME).first()
        if business:
            print(f"Business '{DEMO_BUSINESS_NAME}' already exists (id={business.id}), skipping seed.")
            return

        business = Business(
            name=DEMO_BUSINESS_NAME,
            hours="Mon-Sun 18:00-23:00",
            address="123 Olive Street, São Paulo, SP",
            timezone="America/Sao_Paulo",
            payment_provider_keys=None,
        )
        session.add(business)
        session.flush()  # assigns business.id

        for item in PRODUCTS:
            session.add(Product(business_id=business.id, **item))

        session.commit()
        print(f"Seeded business '{business.name}' (id={business.id}) with {len(PRODUCTS)} products.")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
