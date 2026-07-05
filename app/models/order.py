from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.db import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    customer_phone = Column(String(32), nullable=False)
    items = Column(JSON, nullable=False)
    total = Column(Numeric(10, 2), nullable=False)
    status = Column(String(32), nullable=False, server_default="pending")
    payment_link = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    business = relationship("Business", backref="orders")
