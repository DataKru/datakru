import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.consulting_inquiry import ConsultingInquiry
from app.schemas.consulting import ConsultingInquiryCreate
from app.services.consulting_notify import notify_consulting_inquiry

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/consulting-inquiry")
async def submit_consulting_inquiry(
    body: ConsultingInquiryCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Save consulting lead to DB; optionally email founder if SMTP is configured."""
    if body.website and body.website.strip():
        return {
            "status": "success",
            "message": "Thanks — we'll be in touch within one business day.",
        }

    row = ConsultingInquiry(
        name=body.name.strip(),
        email=body.email.strip().lower(),
        company=body.company.strip() if body.company else None,
        message=body.message.strip(),
        inquiry_type=body.inquiry_type.strip() or "architecture_sprint",
    )
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
    except Exception as exc:
        logger.exception("Failed to save consulting inquiry")
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save your request. Please email us directly.") from exc

    background_tasks.add_task(notify_consulting_inquiry, row)
    return {
        "status": "success",
        "message": "Thanks — we'll be in touch within one business day.",
    }
