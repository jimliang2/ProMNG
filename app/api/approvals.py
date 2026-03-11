from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user, _log_activity

router = APIRouter()

def _approval_to_response(a):
    d = {c.name: getattr(a, c.name) for c in a.__table__.columns}
    d["approver_name"] = a.approver_user.full_name if a.approver_user else None
    return d

@router.get("/approvals", response_model=List[schemas.ApprovalResponse])
def get_approvals(
    search: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.Approval).options(joinedload(models.Approval.approver_user))
    if search:
        query = query.filter(models.Approval.title.contains(search))
    if status:
        query = query.filter(models.Approval.status == status)
    results = query.offset(skip).limit(limit).all()
    return [_approval_to_response(a) for a in results]

@router.post("/approvals", response_model=schemas.ApprovalResponse)
def create_approval(approval: schemas.ApprovalCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_approval = models.Approval(**approval.model_dump())
    db.add(db_approval)
    db.commit()
    db.refresh(db_approval)
    _log_activity(db, current_user.id, "create", "approval", db_approval.id, f"新增簽核: {db_approval.title}")
    return db_approval

@router.put("/approvals/{approval_id}", response_model=schemas.ApprovalResponse)
def update_approval(approval_id: int, approval_update: schemas.ApprovalUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    approval = db.query(models.Approval).options(joinedload(models.Approval.approver_user)).filter(models.Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    
    update_data = approval_update.model_dump(exclude_unset=True)
    new_status = update_data.get("status")
    if new_status and new_status in ("approved", "rejected") and approval.status == "pending":
        update_data["approver_id"] = current_user.id
        update_data["approved_at"] = datetime.utcnow()
    for key, value in update_data.items():
        setattr(approval, key, value)
    db.commit()
    db.refresh(approval)
    approval = db.query(models.Approval).options(joinedload(models.Approval.approver_user)).filter(models.Approval.id == approval_id).first()
    _log_activity(db, current_user.id, "update", "approval", approval.id, f"更新簽核: {approval.title}")
    return _approval_to_response(approval)

@router.delete("/approvals/{approval_id}")
def delete_approval(approval_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    approval = db.query(models.Approval).filter(models.Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    approval_title = approval.title
    db.delete(approval)
    db.commit()
    _log_activity(db, current_user.id, "delete", "approval", approval_id, f"刪除簽核: {approval_title}")
    return {"message": "Approval deleted"}
