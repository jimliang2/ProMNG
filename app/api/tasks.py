from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user, _log_activity

router = APIRouter()

@router.get("/tasks", response_model=List[schemas.TaskResponse])
def get_tasks(
    search: Optional[str] = None,
    status: Optional[str] = None,
    assignee_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.Task)
    if search:
        query = query.filter(models.Task.title.contains(search))
    if status:
        query = query.filter(models.Task.status == status)
    if assignee_id:
        query = query.filter(models.Task.assignee_id == assignee_id)
    return query.offset(skip).limit(limit).all()

@router.post("/tasks", response_model=schemas.TaskResponse)
def create_task(task: schemas.TaskCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_task = models.Task(**task.model_dump())
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    _log_activity(db, current_user.id, "create", "task", db_task.id, f"新增任務: {db_task.title}")
    return db_task

@router.put("/tasks/batch-status")
def batch_update_task_status(
    body: dict,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task_ids = body.get("task_ids", [])
    new_status = body.get("status", "")
    if new_status not in ("todo", "in_progress", "done"):
        raise HTTPException(status_code=400, detail="Invalid status")
    if not task_ids or len(task_ids) > 100:
        raise HTTPException(status_code=400, detail="task_ids must be 1-100")
    updated = db.query(models.Task).filter(models.Task.id.in_(task_ids)).update(
        {models.Task.status: new_status}, synchronize_session='fetch'
    )
    if new_status == "done":
        db.query(models.Task).filter(models.Task.id.in_(task_ids)).update(
            {models.Task.progress: 100}, synchronize_session='fetch'
        )
    db.commit()
    _log_activity(db, current_user.id, "update", "task", None, f"批次更新 {updated} 個任務狀態為 {new_status}")
    return {"message": f"Updated {updated} tasks", "updated": updated}

@router.put("/tasks/{task_id}", response_model=schemas.TaskResponse)
def update_task(task_id: int, task_update: schemas.TaskUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    for key, value in task_update.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    _log_activity(db, current_user.id, "update", "task", task.id, f"更新任務: {task.title}")
    return task

@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    # Cascade: clear predecessor refs, delete documents
    db.query(models.Task).filter(models.Task.predecessor_id == task_id).update({models.Task.predecessor_id: None}, synchronize_session='fetch')
    db.query(models.Document).filter(models.Document.task_id == task_id).delete()
    task_title = task.title
    db.delete(task)
    db.commit()
    _log_activity(db, current_user.id, "delete", "task", task_id, f"刪除任務: {task_title}")
    return {"message": "Task deleted"}
