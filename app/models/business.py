from sqlalchemy import Column, Integer, String, Text

from app.db import Base


class Business(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    hours = Column(Text, nullable=True)
    address = Column(Text, nullable=True)
    timezone = Column(String(64), nullable=False, server_default="UTC")
    # Encrypted at rest; never logged or returned through tool calls.
    payment_provider_keys = Column(Text, nullable=True)
