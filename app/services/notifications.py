"""
Notification service: checks for alerts and sends via Email / LINE / In-App.
"""
import os
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from typing import List, Optional

import urllib.request
import urllib.error
import json

from sqlalchemy.orm import Session
from app.models import models

logger = logging.getLogger(__name__)

# --------------- Config from env ---------------
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER or "noreply@promng.local")

LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")

# --------------- Email sender ---------------

def _send_email(to: str, subject: str, body_html: str) -> bool:
    if not SMTP_HOST or not to:
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SMTP_FROM
        msg["To"] = to
        msg.attach(MIMEText(body_html, "html", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            if SMTP_PORT != 25:
                server.starttls()
            if SMTP_USER and SMTP_PASS:
                server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_FROM, [to], msg.as_string())
        return True
    except Exception as e:
        logger.error("Email send failed to %s: %s", to, e)
        return False

# --------------- LINE Messaging API sender ---------------

def _send_line_message(line_user_id: str, text: str) -> bool:
    if not LINE_CHANNEL_ACCESS_TOKEN or not line_user_id:
        return False
    try:
        payload = json.dumps({
            "to": line_user_id,
            "messages": [{"type": "text", "text": text}]
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.line.me/v2/bot/message/push",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception as e:
        logger.error("LINE send failed to %s: %s", line_user_id, e)
        return False

# --------------- Notification log helper ---------------

def _log_notification(db: Session, user_id: int, category: str, title: str,
                      message: str, channel: str, success: bool, entity_type: str = "",
                      entity_id: int = 0):
    log = models.NotificationLog(
        user_id=user_id,
        category=category,
        title=title,
        message=message,
        channel=channel,
        success=success,
        entity_type=entity_type,
        entity_id=entity_id
    )
    db.add(log)

# --------------- Core check & send ---------------

def check_and_send_notifications(db: Session):
    """Main entry: scan for overdue tasks, pending approvals, sample deadlines and notify."""
    today = datetime.utcnow().date()
    week_later = today + timedelta(days=7)
    alerts: List[dict] = []

    # 1) Overdue tasks
    overdue_tasks = (
        db.query(models.Task)
        .filter(models.Task.status != "done",
                models.Task.end_date.isnot(None),
                models.Task.end_date < str(today))
        .all()
    )
    for t in overdue_tasks:
        if t.assignee_id:
            alerts.append({
                "user_id": t.assignee_id,
                "category": "overdue_task",
                "title": "任務逾期提醒",
                "message": f"任務 「{t.title}」 已超過截止日期 ({t.end_date})，請盡快處理。",
                "entity_type": "task",
                "entity_id": t.id
            })

    # 2) Pending approvals (notify approver or all admins)
    pending_approvals = (
        db.query(models.Approval)
        .filter(models.Approval.status == "pending")
        .all()
    )
    admin_ids = [u.id for u in db.query(models.User).filter(
        models.User.role == "admin", models.User.is_active.is_(True)).all()]
    for a in pending_approvals:
        targets = [a.approver_id] if a.approver_id else admin_ids
        for uid in targets:
            if uid:
                alerts.append({
                    "user_id": uid,
                    "category": "pending_approval",
                    "title": "待審核簽核",
                    "message": f"簽核 「{a.title}」 等待您的審核。",
                    "entity_type": "approval",
                    "entity_id": a.id
                })

    # 3) Sample deadlines within 7 days
    samples = (
        db.query(models.SampleRequest)
        .filter(models.SampleRequest.status.notin_(["completed", "cancelled"]),
                models.SampleRequest.delivery_date.isnot(None),
                models.SampleRequest.delivery_date >= str(today),
                models.SampleRequest.delivery_date <= str(week_later))
        .all()
    )
    for s in samples:
        if s.requester_id:
            alerts.append({
                "user_id": s.requester_id,
                "category": "sample_deadline",
                "title": "樣品交付即將到期",
                "message": f"樣品 「{s.name}」 交付日期為 {s.delivery_date}，請確認進度。",
                "entity_type": "sample",
                "entity_id": s.id
            })

    # De-dup: skip if same user+entity was notified in last 24h
    cutoff = datetime.utcnow() - timedelta(hours=24)
    sent_count = {"email": 0, "line": 0, "in_app": 0}

    for alert in alerts:
        uid = alert["user_id"]
        etype = alert["entity_type"]
        eid = alert["entity_id"]

        existing = (
            db.query(models.NotificationLog)
            .filter(models.NotificationLog.user_id == uid,
                    models.NotificationLog.entity_type == etype,
                    models.NotificationLog.entity_id == eid,
                    models.NotificationLog.created_at >= cutoff)
            .first()
        )
        if existing:
            continue

        user = db.query(models.User).get(uid)
        if not user or not user.is_active:
            continue

        # Always log in-app
        _log_notification(db, uid, alert["category"], alert["title"],
                          alert["message"], "in_app", True, etype, eid)
        sent_count["in_app"] += 1

        # Email if user opted in and has email
        notify_email = getattr(user, "notify_email", True)
        if notify_email and user.email:
            subject = f"[ProMNG] {alert['title']}"
            html = f"""<div style="font-family:sans-serif;max-width:560px;">
<h3 style="color:#2563eb;">{alert['title']}</h3>
<p>{alert['message']}</p>
<hr style="border:none;border-top:1px solid #e5e7eb;">
<p style="font-size:12px;color:#9ca3af;">此為 ProMNG 系統自動通知，請勿回覆。</p>
</div>"""
            ok = _send_email(user.email, subject, html)
            _log_notification(db, uid, alert["category"], alert["title"],
                              alert["message"], "email", ok, etype, eid)
            if ok:
                sent_count["email"] += 1

        # LINE if user opted in and has line_user_id
        notify_line = getattr(user, "notify_line", False)
        line_uid = getattr(user, "line_user_id", None)
        if notify_line and line_uid:
            text = f"📢 {alert['title']}\n{alert['message']}"
            ok = _send_line_message(line_uid, text)
            _log_notification(db, uid, alert["category"], alert["title"],
                              alert["message"], "line", ok, etype, eid)
            if ok:
                sent_count["line"] += 1

    db.commit()
    logger.info("Notification check done: %s", sent_count)
    return sent_count
