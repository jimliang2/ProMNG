from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user, _log_activity

router = APIRouter()

def generate_sample_no(db: Session):
    today = datetime.now().strftime("%Y%m%d")
    count = db.query(models.SampleRequest).filter(
        models.SampleRequest.sample_no.like(f"SA-{today}%")
    ).count() + 1
    return f"SA-{today}-{count:04d}"

@router.get("/samples", response_model=List[schemas.SampleRequestResponse])
def get_samples(
    search: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.SampleRequest)
    if search:
        query = query.filter(models.SampleRequest.name.contains(search))
    if status:
        query = query.filter(models.SampleRequest.status == status)
    return query.order_by(models.SampleRequest.created_at.desc()).offset(skip).limit(limit).all()

@router.post("/samples", response_model=schemas.SampleRequestResponse)
def create_sample(sample: schemas.SampleRequestCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    sample_data = sample.model_dump()
    sample_no = generate_sample_no(db)
    sample_data["sample_no"] = sample_no
    
    db_sample = models.SampleRequest(**sample_data)
    db.add(db_sample)
    db.commit()
    db.refresh(db_sample)
    _log_activity(db, current_user.id, "create", "sample", db_sample.id, f"新增樣品需求: {db_sample.name}")
    return db_sample

@router.put("/samples/{sample_id}", response_model=schemas.SampleRequestResponse)
def update_sample(sample_id: int, sample_update: schemas.SampleRequestUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    sample = db.query(models.SampleRequest).filter(models.SampleRequest.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample request not found")
    
    for key, value in sample_update.model_dump(exclude_unset=True).items():
        setattr(sample, key, value)
    db.commit()
    db.refresh(sample)
    _log_activity(db, current_user.id, "update", "sample", sample.id, f"更新樣品: {sample.name}")
    return sample

@router.delete("/samples/{sample_id}")
def delete_sample(sample_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    sample = db.query(models.SampleRequest).filter(models.SampleRequest.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample request not found")
    sample_name = sample.name
    db.delete(sample)
    db.commit()
    _log_activity(db, current_user.id, "delete", "sample", sample_id, f"刪除樣品: {sample_name}")
    return {"message": "Sample request deleted"}
