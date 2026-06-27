from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class ConsultingInquiryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    company: Optional[str] = Field(default=None, max_length=200)
    message: str = Field(min_length=10, max_length=4000)
    inquiry_type: str = Field(default="architecture_sprint", max_length=50)
    # Honeypot — bots often fill hidden fields; leave empty.
    website: Optional[str] = Field(default=None, max_length=200)
