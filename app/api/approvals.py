from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.models import models
from app.schemas import schemas

router = APIRouter()

@router.get("/approvals", response_model=List[schemas.ApprovalResponse])
def get_approvals(db: Session = Depends(get_db)):
    return db.query(models.Approval).all()

@router.post("/approvals", response_model=schemas.ApprovalResponse)
def create_approval(approval: schemas.ApprovalCreate, db: Session = Depends(get_db)):
    db_approval = models.Approval(**approval.model_dump())
    db.add(db_approval)
    db.commit()
    db.refresh(db_approval)
    return db_approval

@router.put("/approvals/{approval_id}", response_model=schemas.ApprovalResponse)
def update_approval(approval_id: int, approval_update: schemas.ApprovalUpdate, db: Session = Depends(get_db)):
    approval = db.query(models.Approval).filter(models.Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    
    for key, value in approval_update.model_dump(exclude_unset=True).items():
        setattr(approval, key, value)
    db.commit()
    db.refresh(approval)
    return approval

@router.delete("/approvals/{approval_id}")
def delete_approval(approval_id: int, db: Session = Depends(get_db)):
    approval = db.query(models.Approval).filter(models.Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    db.delete(approval)
    db.commit()
    return {"message": "Approval deleted"}
