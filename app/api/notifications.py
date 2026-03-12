"""Notification API: list logs, mark read, update preferences, trigger check."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.core.database import get_db
from app.models import models
from app.api.auth import get_current_user

router = APIRouter()


class NotifyPrefsUpdate(BaseModel):
    notify_email: Optional[bool] = None
    notify_line: Optional[bool] = None
    line_user_id: Optional[str] = None


# GET /notifications — current user's in-app notifications
@router.get("/notifications")
def list_notifications(limit: int = 50, db: Session = Depends(get_db),
                       current_user: models.User = Depends(get_current_user)):
    logs = (
        db.query(models.NotificationLog)
        .filter(models.NotificationLog.user_id == current_user.id,
                models.NotificationLog.channel == "in_app")
        .order_by(models.NotificationLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": n.id,
            "category": n.category,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "entity_type": n.entity_type,
            "entity_id": n.entity_id,
            "created_at": n.created_at.isoformat() if n.created_at else None
        }
        for n in logs
    ]


# PUT /notifications/{id}/read
@router.put("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db),
                           current_user: models.User = Depends(get_current_user)):
    n = db.query(models.NotificationLog).get(notification_id)
    if not n or n.user_id != current_user.id:
        raise HTTPException(404, "通知不存在")
    n.is_read = True
    db.commit()
    return {"ok": True}


# PUT /notifications/read-all
@router.put("/notifications/read-all")
def mark_all_read(db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    db.query(models.NotificationLog).filter(
        models.NotificationLog.user_id == current_user.id,
        models.NotificationLog.is_read.is_(False)
    ).update({"is_read": True})
    db.commit()
    return {"ok": True}


# GET /notifications/prefs
@router.get("/notifications/prefs")
def get_prefs(current_user: models.User = Depends(get_current_user)):
    return {
        "notify_email": getattr(current_user, "notify_email", True),
        "notify_line": getattr(current_user, "notify_line", False),
        "line_user_id": getattr(current_user, "line_user_id", None) or "",
        "email": current_user.email or ""
    }


# PUT /notifications/prefs
@router.put("/notifications/prefs")
def update_prefs(body: NotifyPrefsUpdate, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    if body.notify_email is not None:
        current_user.notify_email = body.notify_email
    if body.notify_line is not None:
        current_user.notify_line = body.notify_line
    if body.line_user_id is not None:
        current_user.line_user_id = body.line_user_id.strip() or None
    db.commit()
    return {"ok": True}


# POST /notifications/trigger — admin manually trigger notification check
@router.post("/notifications/trigger")
def trigger_check(db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(403, "僅管理員可手動觸發")
    from app.services.notifications import check_and_send_notifications
    result = check_and_send_notifications(db)
    return result
