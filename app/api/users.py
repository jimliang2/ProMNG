from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from ..core.database import get_db
from ..models import models
from ..schemas import schemas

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
def get_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    users = db.query(models.User).offset(skip).limit(limit).all()

    result = []
    for u in users:
        active_tasks = db.query(models.Task).filter(
            models.Task.assignee_id == u.id,
            models.Task.status.in_(["todo", "in_progress"])
        ).count()

        workload = active_tasks * 15
        if workload > 100:
            workload = 100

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
def update_user_role(user_id: int, role_update: schemas.UserUpdate, db: Session = Depends(get_db)):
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

