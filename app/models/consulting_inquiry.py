from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.database import Base


class ConsultingInquiry(Base):
    __tablename__ = "consulting_inquiries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(200), nullable=False, index=True)
    company = Column(String(200), nullable=True)
    message = Column(Text, nullable=False)
    inquiry_type = Column(String(50), nullable=False, default="architecture_sprint")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
