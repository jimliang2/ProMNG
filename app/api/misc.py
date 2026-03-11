from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.models import models
from app.schemas import schemas

router = APIRouter()

@router.get("/permissions", response_model=List[schemas.PermissionSchema])
def get_permissions(db: Session = Depends(get_db)):
    return db.query(models.Permission).all()

@router.put("/permissions/{feature}", response_model=schemas.PermissionSchema)
def update_permission(feature: str, perm_update: schemas.PermissionUpdate, db: Session = Depends(get_db)):
    permission = db.query(models.Permission).filter(models.Permission.feature == feature).first()
    if not permission:
        permission = models.Permission(feature=feature)
        db.add(permission)
    
    permission.admin = perm_update.admin
    permission.manager = perm_update.manager
    permission.engineer = perm_update.engineer
    permission.member = perm_update.member
    
    db.commit()
    db.refresh(permission)
    return permission

@router.get("/dashboard", response_model=schemas.DashboardStats)
def get_dashboard(db: Session = Depends(get_db)):
    total_products = db.query(models.Product).count()
    total_sample_requests = db.query(models.SampleRequest).count()
    total_projects = db.query(models.Project).filter(models.Project.status == "active").count()
    pending_approvals = db.query(models.Approval).filter(models.Approval.status == "pending").count()
    completed_tasks = db.query(models.Task).filter(models.Task.status == "done").count()
    delayed_products = db.query(models.Product).filter(models.Product.actual_progress < models.Product.planned_progress).count()
    
    return {
        "total_products": total_products,
        "total_sample_requests": total_sample_requests,
        "total_projects": total_projects,
        "pending_approvals": pending_approvals,
        "completed_tasks": completed_tasks,
        "delayed_products": delayed_products
    }
