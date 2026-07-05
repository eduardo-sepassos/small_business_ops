from app.db import SessionLocal
from app.models import Business


def get_business_info(business_id: int) -> dict:
    session = SessionLocal()
    try:
        business = session.get(Business, business_id)
        if business is None:
            raise ValueError(f"No business found with id {business_id}")

        return {
            "id": business.id,
            "name": business.name,
            "hours": business.hours,
            "address": business.address,
            "timezone": business.timezone,
        }
    finally:
        session.close()
