from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user, _log_activity

router = APIRouter()

@router.get("/projects", response_model=List[schemas.ProjectResponse])
def get_projects(
    search: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.Project)
    if search:
        query = query.filter(models.Project.name.contains(search))
    if status:
        query = query.filter(models.Project.status == status)
    return query.offset(skip).limit(limit).all()

@router.post("/projects", response_model=schemas.ProjectResponse)
def create_project(project: schemas.ProjectCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_project = models.Project(**project.model_dump())
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    _log_activity(db, current_user.id, "create", "project", db_project.id, f"新增專案: {db_project.name}")
    return db_project

@router.put("/projects/{project_id}", response_model=schemas.ProjectResponse)
def update_project(project_id: int, project_update: schemas.ProjectUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    for key, value in project_update.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    _log_activity(db, current_user.id, "update", "project", project.id, f"更新專案: {project.name}")
    return project

@router.delete("/projects/{project_id}")
def delete_project(project_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    # Cascade: delete tasks under this project
    db.query(models.Task).filter(models.Task.project_id == project_id).delete()
    project_name = project.name
    db.delete(project)
    db.commit()
    _log_activity(db, current_user.id, "delete", "project", project_id, f"刪除專案: {project_name}")
    return {"message": "Project deleted"}
