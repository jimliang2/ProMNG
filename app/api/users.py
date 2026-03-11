from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List

from ..core.database import get_db
from ..models import models
from ..schemas import schemas
from ..api.auth import get_current_user

router = APIRouter()

ROLE_NAMES = {
    "admin": "Admin",
    "pm": "PM",
    "pjm": "PJM",
    "lead_engineer": "Lead Engineer",
    "engineer": "Engineer",
    "member": "Member",
    "manager": "Manager",
}

@router.get("/", response_model=List[schemas.UserWithWorkload])
def get_users(current_user: models.User = Depends(get_current_user), skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    users = db.query(models.User).offset(skip).limit(limit).all()

    # Batch query: count active tasks per user in one SQL instead of N+1
    user_ids = [u.id for u in users]
    workload_counts = {}
    if user_ids:
        rows = db.query(
            models.Task.assignee_id,
            func.count(models.Task.id)
        ).filter(
            models.Task.assignee_id.in_(user_ids),
            models.Task.status.in_(["todo", "in_progress"])
        ).group_by(models.Task.assignee_id).all()
        workload_counts = {row[0]: row[1] for row in rows}

    result = []
    for u in users:
        active_tasks = workload_counts.get(u.id, 0)
        workload = min(active_tasks * 15, 100)

        user_data = schemas.UserWithWorkload(
            id=u.id,
            username=u.username,
            full_name=u.full_name,
            email=u.email,
            role=u.role,
            department=u.department,
            is_active=u.is_active,
            created_at=u.created_at,
            role_name=ROLE_NAMES.get(u.role, "Member"),
            workload=workload,
            dept=u.department
        )
        result.append(user_data)

    return result

@router.put("/{user_id}/role", response_model=schemas.UserResponse)
def update_user_role(user_id: int, role_update: schemas.UserUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if role_update.full_name:
        db_user.full_name = role_update.full_name
    if role_update.email is not None:
        db_user.email = role_update.email
    if role_update.role:
        db_user.role = role_update.role
    if role_update.department:
        db_user.department = role_update.department
    if role_update.is_active is not None:
        db_user.is_active = role_update.is_active

    db.commit()
    db.refresh(db_user)
    return db_user

