from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from app.core.database import get_db
from app.models import models
from app.schemas import schemas

router = APIRouter()

def generate_sample_no(db: Session):
    today = datetime.now().strftime("%Y%m%d")
    count = db.query(models.SampleRequest).filter(
        models.SampleRequest.sample_no.like(f"SA-{today}%")
    ).count() + 1
    return f"SA-{today}-{count:04d}"

@router.get("/samples", response_model=List[schemas.SampleRequestResponse])
def get_samples(db: Session = Depends(get_db)):
    return db.query(models.SampleRequest).order_by(models.SampleRequest.created_at.desc()).all()

@router.post("/samples", response_model=schemas.SampleRequestResponse)
def create_sample(sample: schemas.SampleRequestCreate, db: Session = Depends(get_db)):
    sample_data = sample.model_dump()
    sample_no = generate_sample_no(db)
    sample_data["sample_no"] = sample_no
    
    db_sample = models.SampleRequest(**sample_data)
    db.add(db_sample)
    db.commit()
    db.refresh(db_sample)
    return db_sample

@router.put("/samples/{sample_id}", response_model=schemas.SampleRequestResponse)
def update_sample(sample_id: int, sample_update: schemas.SampleRequestUpdate, db: Session = Depends(get_db)):
    sample = db.query(models.SampleRequest).filter(models.SampleRequest.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample request not found")
    
    for key, value in sample_update.model_dump(exclude_unset=True).items():
        setattr(sample, key, value)
    db.commit()
    db.refresh(sample)
    return sample

@router.delete("/samples/{sample_id}")
def delete_sample(sample_id: int, db: Session = Depends(get_db)):
    sample = db.query(models.SampleRequest).filter(models.SampleRequest.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample request not found")
    db.delete(sample)
    db.commit()
    return {"message": "Sample request deleted"}
