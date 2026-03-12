from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func
from typing import List, Optional

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user, _log_activity

router = APIRouter()

NPI_PHASE_ORDER = ['P0', 'C0', 'P1', 'C1', 'P2', 'C2', 'P3', 'MP']

def _phase_sort_key(phase_name: str) -> int:
    try:
        return NPI_PHASE_ORDER.index(phase_name)
    except ValueError:
        return 999

def _build_product_response(p, db: Session = None) -> dict:
    """Build product response. Expects p to have phases, tasks, pm_user, pjm_user, rd_user eagerly loaded."""
    from datetime import date as _date
    phases = sorted(p.phases, key=lambda ph: _phase_sort_key(ph.phase))
    phases_list = [ph.phase for ph in phases]
    phases_detail = []
    for ph in phases:
        phases_detail.append({
            "id": ph.id,
            "name": ph.phase,
            "planned_start_date": ph.planned_start,
            "planned_end_date": ph.planned_end,
            "actual_start_date": ph.actual_start,
            "actual_end_date": ph.actual_end,
            "content": ph.content
        })

    # Aggregate planned schedule from phases
    planned_starts = [ph.planned_start for ph in phases if ph.planned_start]
    planned_ends = [ph.planned_end for ph in phases if ph.planned_end]
    schedule_planned_start = min(planned_starts) if planned_starts else None
    schedule_planned_end = max(planned_ends) if planned_ends else None

    # Aggregate actual schedule from tasks (eagerly loaded)
    tasks = p.tasks
    actual_starts = [t.start_date for t in tasks if t.start_date]
    actual_ends = [t.end_date for t in tasks if t.end_date]
    schedule_actual_start = min(actual_starts) if actual_starts else None
    schedule_actual_end = max(actual_ends) if actual_ends else None

    # Normalize to date strings
    def _to_datestr(v):
        if v is None:
            return None
        if hasattr(v, 'strftime'):
            return v.strftime('%Y-%m-%d')
        return str(v)[:10]

    schedule_planned_start = _to_datestr(schedule_planned_start)
    schedule_planned_end = _to_datestr(schedule_planned_end)
    schedule_actual_start = _to_datestr(schedule_actual_start)
    schedule_actual_end = _to_datestr(schedule_actual_end)

    # Schedule variance
    schedule_status = None
    schedule_delta = None
    if schedule_planned_end and schedule_actual_end:
        from datetime import datetime as _dt
        pe = _dt.strptime(schedule_planned_end, '%Y-%m-%d').date()
        ae = _dt.strptime(schedule_actual_end, '%Y-%m-%d').date()
        schedule_delta = (pe - ae).days
        schedule_status = 'ahead' if schedule_delta > 0 else ('behind' if schedule_delta < 0 else 'on-track')
    elif schedule_planned_end and not schedule_actual_end:
        from datetime import datetime as _dt
        pe = _dt.strptime(schedule_planned_end, '%Y-%m-%d').date()
        if _date.today() > pe:
            schedule_delta = (pe - _date.today()).days
            schedule_status = 'behind'

    # PM / PJM / RD names (eagerly loaded via joinedload)
    pm_name = p.pm_user.full_name if p.pm_user else None
    pjm_name = p.pjm_user.full_name if p.pjm_user else None
    rd_name = p.rd_user.full_name if p.rd_user else None

    return {
        "id": p.id,
        "name": p.name,
        "type": p.type,
        "description": p.description,
        "status": p.status,
        "planned_progress": p.planned_progress,
        "actual_progress": p.actual_progress,
        "planned": p.planned_progress,
        "actual": p.actual_progress,
        "start_date": p.start_date,
        "end_date": p.end_date,
        "created_at": p.created_at,
        "phases": phases_list,
        "phases_detail": phases_detail,
        "pm_id": p.pm_id,
        "pjm_id": p.pjm_id,
        "rd_id": p.rd_id,
        "pm_name": pm_name,
        "pjm_name": pjm_name,
        "rd_name": rd_name,
        "schedule_planned_start": schedule_planned_start,
        "schedule_planned_end": schedule_planned_end,
        "schedule_actual_start": schedule_actual_start,
        "schedule_actual_end": schedule_actual_end,
        "schedule_status": schedule_status,
        "schedule_delta": schedule_delta
    }

def _product_query(db: Session):
    """Base query with eager loading to avoid N+1."""
    return db.query(models.Product).options(
        joinedload(models.Product.pm_user),
        joinedload(models.Product.pjm_user),
        joinedload(models.Product.rd_user),
        selectinload(models.Product.phases),
        selectinload(models.Product.tasks),
    )

@router.get("/products", response_model=List[schemas.ProductResponse])
def get_products(
    search: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = _product_query(db)
    if search:
        query = query.filter(models.Product.name.contains(search))
    if status:
        query = query.filter(models.Product.status == status)
    products = query.offset(skip).limit(limit).all()
    return [_build_product_response(p) for p in products]

@router.post("/products", response_model=schemas.ProductResponse)
def create_product(product: schemas.ProductCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_product = models.Product(**product.model_dump())
    db.add(db_product)
    db.flush()
    # Auto-create P0 phase for new product
    p0 = models.ProductPhaseRecord(
        product_id=db_product.id,
        phase="P0",
        status="pending"
    )
    db.add(p0)
    db.commit()
    db.refresh(db_product)
    product = _product_query(db).filter(models.Product.id == db_product.id).first()
    _log_activity(db, current_user.id, "create", "product", db_product.id, f"新增產品: {db_product.name}")
    return _build_product_response(product)

@router.put("/products/{product_id}", response_model=schemas.ProductResponse)
def update_product(product_id: int, product_update: schemas.ProductUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    product = _product_query(db).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    for key, value in product_update.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    product = _product_query(db).filter(models.Product.id == product.id).first()
    _log_activity(db, current_user.id, "update", "product", product.id, f"更新產品: {product.name}")
    return _build_product_response(product)

@router.delete("/products/{product_id}")
def delete_product(product_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    # Cascade delete children
    db.query(models.Document).filter(models.Document.product_id == product_id).delete()
    db.query(models.PhaseMeeting).filter(models.PhaseMeeting.product_id == product_id).delete()
    # Clear predecessor refs before deleting tasks
    task_ids = [t.id for t in db.query(models.Task.id).filter(models.Task.product_id == product_id).all()]
    if task_ids:
        db.query(models.Task).filter(models.Task.predecessor_id.in_(task_ids)).update({models.Task.predecessor_id: None}, synchronize_session='fetch')
    db.query(models.Task).filter(models.Task.product_id == product_id).delete()
    db.query(models.Project).filter(models.Project.product_id == product_id).delete()
    db.query(models.SampleRequest).filter(models.SampleRequest.product_id == product_id).delete()
    db.query(models.ProductPhaseRecord).filter(models.ProductPhaseRecord.product_id == product_id).delete()
    product_name = product.name
    db.delete(product)
    db.commit()
    _log_activity(db, current_user.id, "delete", "product", product_id, f"刪除產品: {product_name}")
    return {"message": "Product deleted"}

@router.post("/products/{product_id}/clone", response_model=schemas.ProductResponse)
def clone_product(product_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    source = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Product not found")
    new_product = models.Product(
        name=f"{source.name} (Copy)",
        type=source.type,
        description=source.description,
        status="planning",
        planned_progress=0,
        actual_progress=0,
        pm_id=source.pm_id,
        pjm_id=source.pjm_id,
        rd_id=source.rd_id,
    )
    db.add(new_product)
    db.flush()
    # Clone phases
    phases = db.query(models.ProductPhaseRecord).filter(models.ProductPhaseRecord.product_id == product_id).all()
    for ph in phases:
        new_ph = models.ProductPhaseRecord(
            product_id=new_product.id,
            phase=ph.phase,
            planned_start=ph.planned_start,
            planned_end=ph.planned_end,
            status="pending",
            content=ph.content,
        )
        db.add(new_ph)
    db.commit()
    db.refresh(new_product)
    product = _product_query(db).filter(models.Product.id == new_product.id).first()
    _log_activity(db, current_user.id, "create", "product", new_product.id, f"複製產品: {source.name} → {new_product.name}")
    return _build_product_response(product)

@router.post("/products/{product_id}/phases", response_model=schemas.ProductPhaseSchema)
def create_product_phase(product_id: int, phase: schemas.ProductPhaseCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    phase_data = phase.model_dump()
    phase_data['product_id'] = product_id
    db_phase = models.ProductPhaseRecord(**phase_data)
    db.add(db_phase)
    db.commit()
    db.refresh(db_phase)
    return db_phase

@router.delete("/products/{product_id}/phases/{phase_id}")
def delete_product_phase(product_id: int, phase_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    phase = db.query(models.ProductPhaseRecord).filter(
        models.ProductPhaseRecord.id == phase_id,
        models.ProductPhaseRecord.product_id == product_id
    ).first()
    if not phase:
        raise HTTPException(status_code=404, detail="Phase not found")
    # Delete related tasks, meetings, projects, and documents
    db.query(models.Document).filter(models.Document.phase_id == phase_id).delete()
    db.query(models.Task).filter(models.Task.phase_id == phase_id).delete()
    db.query(models.PhaseMeeting).filter(models.PhaseMeeting.phase_id == phase_id).delete()
    db.query(models.Project).filter(models.Project.phase_id == phase_id).delete()
    db.delete(phase)
    db.commit()
    return {"message": "Phase deleted"}


@router.put("/products/{product_id}/phases/{phase_id}", response_model=schemas.ProductPhaseSchema)
def update_product_phase(product_id: int, phase_id: int, phase_update: schemas.PhaseUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    phase = db.query(models.ProductPhaseRecord).filter(
        models.ProductPhaseRecord.id == phase_id,
        models.ProductPhaseRecord.product_id == product_id
    ).first()
    if not phase:
        raise HTTPException(status_code=404, detail="Phase not found")

    mapping = {
        "planned_start_date": "planned_start",
        "planned_end_date": "planned_end",
        "actual_start_date": "actual_start",
        "actual_end_date": "actual_end",
        "content": "content"
    }

    for key, value in phase_update.model_dump(exclude_unset=True).items():
        db_key = mapping.get(key, key)
        if hasattr(phase, db_key) and value is not None:
            setattr(phase, db_key, value)

    db.commit()
    db.refresh(phase)
    return phase


# ========== Phase Projects ==========

@router.get("/products/{product_id}/phases/{phase_id}/projects")
def get_phase_projects(product_id: int, phase_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = db.query(models.Project).filter(
        models.Project.product_id == product_id,
        models.Project.phase_id == phase_id
    ).order_by(models.Project.created_at).all()
    result = []
    for p in projects:
        owner_name = ""
        if p.owner_user:
            owner_name = p.owner_user.full_name
        result.append({
            "id": p.id, "name": p.name, "description": p.description,
            "status": p.status, "progress": p.progress,
            "owner_id": p.owner_id, "owner_name": owner_name,
            "phase_id": p.phase_id, "product_id": p.product_id,
            "start_date": str(p.start_date) if p.start_date else None,
            "end_date": str(p.end_date) if p.end_date else None,
            "created_at": p.created_at
        })
    return result

@router.post("/products/{product_id}/phases/{phase_id}/projects")
def create_phase_project(product_id: int, phase_id: int, project_data: schemas.PhaseProjectCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = models.Project(
        name=project_data.name,
        description=project_data.description or "",
        product_id=product_id,
        phase_id=phase_id,
        owner_id=project_data.owner_id,
        status="planning"
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    owner_name = ""
    if project.owner_user:
        owner_name = project.owner_user.full_name
    return {
        "id": project.id, "name": project.name, "description": project.description,
        "status": project.status, "progress": project.progress,
        "owner_id": project.owner_id, "owner_name": owner_name,
        "phase_id": project.phase_id, "product_id": project.product_id,
        "start_date": str(project.start_date) if project.start_date else None,
        "end_date": str(project.end_date) if project.end_date else None,
        "created_at": project.created_at
    }

@router.put("/products/{product_id}/projects/{project_id}")
def update_phase_project(product_id: int, project_id: int, project_update: schemas.PhaseProjectUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    for key, value in project_update.model_dump(exclude_unset=True).items():
        if hasattr(project, key):
            setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return {"id": project.id, "status": project.status, "name": project.name}

@router.delete("/products/{product_id}/projects/{project_id}")
def delete_phase_project(product_id: int, project_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()
    return {"message": "Project deleted"}


# ========== Phase Tasks ==========

def _task_to_dict(t):
    assignee_name = ""
    if t.assignee_user:
        assignee_name = t.assignee_user.full_name
    return {
        "id": t.id, "title": t.title, "description": t.description,
        "status": t.status, "priority": t.priority, "progress": t.progress,
        "assignee_id": t.assignee_id, "assignee_name": assignee_name,
        "phase_id": t.phase_id, "product_id": t.product_id,
        "start_date": t.start_date.isoformat() if t.start_date else None,
        "end_date": t.end_date.isoformat() if t.end_date else None,
        "predecessor_id": t.predecessor_id,
        "sort_order": t.sort_order or 0,
        "created_at": t.created_at,
        "document_count": len(t.documents) if t.documents else 0
    }

@router.get("/products/{product_id}/phases/{phase_id}/tasks")
def get_phase_tasks(product_id: int, phase_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    tasks = db.query(models.Task).options(selectinload(models.Task.documents)).filter(
        models.Task.product_id == product_id,
        models.Task.phase_id == phase_id
    ).order_by(models.Task.sort_order, models.Task.created_at).all()
    return [_task_to_dict(t) for t in tasks]

@router.post("/products/{product_id}/phases/{phase_id}/tasks")
def create_phase_task(product_id: int, phase_id: int, task_data: schemas.PhaseTaskCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import datetime as dt
    start_date = None
    end_date = None
    if task_data.start_date:
        start_date = dt.fromisoformat(task_data.start_date.replace("Z", "+00:00"))
    if task_data.end_date:
        end_date = dt.fromisoformat(task_data.end_date.replace("Z", "+00:00"))
    # Auto-assign sort_order as next in sequence
    max_order = db.query(models.Task).filter(
        models.Task.product_id == product_id,
        models.Task.phase_id == phase_id
    ).count()
    task = models.Task(
        title=task_data.title,
        description=task_data.description or "",
        product_id=product_id,
        phase_id=phase_id,
        assignee_id=task_data.assignee_id,
        priority=task_data.priority,
        start_date=start_date,
        end_date=end_date,
        status="todo",
        sort_order=max_order
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _task_to_dict(task)

@router.put("/products/{product_id}/tasks/{task_id}")
def update_phase_task(product_id: int, task_id: int, task_update: schemas.PhaseTaskUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import datetime as dt, timedelta
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    old_end = task.end_date
    for key, value in task_update.model_dump(exclude_unset=True).items():
        if hasattr(task, key):
            if key in ("start_date", "end_date") and isinstance(value, str):
                value = dt.fromisoformat(value.replace("Z", "+00:00"))
            setattr(task, key, value)
    # Cascade: if end_date changed, shift successor tasks
    if task.end_date and task.end_date != old_end:
        successors = db.query(models.Task).filter(models.Task.predecessor_id == task_id).all()
        for s in successors:
            new_start = task.end_date + timedelta(days=1)
            if s.start_date and s.end_date:
                duration = (s.end_date - s.start_date).days
                s.start_date = new_start
                s.end_date = new_start + timedelta(days=duration)
            else:
                s.start_date = new_start
    db.commit()
    db.refresh(task)
    return _task_to_dict(task)

@router.delete("/products/{product_id}/tasks/{task_id}")
def delete_phase_task(product_id: int, task_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"message": "Task deleted"}

@router.put("/products/{product_id}/phases/{phase_id}/tasks/reorder")
def reorder_phase_tasks(product_id: int, phase_id: int, order_data: schemas.TaskReorder, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Reorder tasks within a phase."""
    for idx, tid in enumerate(order_data.task_ids):
        task = db.query(models.Task).filter(models.Task.id == tid).first()
        if task:
            task.sort_order = idx
    db.commit()
    return {"message": "Reordered"}


# ========== Phase Meetings ==========

@router.get("/products/{product_id}/phases/{phase_id}/meetings")
def get_phase_meetings(product_id: int, phase_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    meetings = db.query(models.PhaseMeeting).filter(
        models.PhaseMeeting.product_id == product_id,
        models.PhaseMeeting.phase_id == phase_id
    ).order_by(models.PhaseMeeting.meeting_date).all()
    return [{
        "id": m.id, "title": m.title, "description": m.description,
        "meeting_date": m.meeting_date, "meeting_time": m.meeting_time,
        "location": m.location, "attendees": m.attendees,
        "status": m.status, "notes": m.notes,
        "phase_id": m.phase_id, "product_id": m.product_id,
        "created_at": m.created_at
    } for m in meetings]

@router.post("/products/{product_id}/phases/{phase_id}/meetings")
def create_phase_meeting(product_id: int, phase_id: int, meeting_data: schemas.PhaseMeetingCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = models.PhaseMeeting(
        phase_id=phase_id,
        product_id=product_id,
        title=meeting_data.title,
        description=meeting_data.description or "",
        meeting_date=meeting_data.meeting_date or "",
        meeting_time=meeting_data.meeting_time or "",
        location=meeting_data.location or "",
        attendees=meeting_data.attendees or "",
        status="scheduled"
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return {
        "id": meeting.id, "title": meeting.title, "description": meeting.description,
        "meeting_date": meeting.meeting_date, "meeting_time": meeting.meeting_time,
        "location": meeting.location, "attendees": meeting.attendees,
        "status": meeting.status, "notes": meeting.notes,
        "phase_id": meeting.phase_id, "product_id": meeting.product_id,
        "created_at": meeting.created_at
    }

@router.put("/products/{product_id}/meetings/{meeting_id}")
def update_phase_meeting(product_id: int, meeting_id: int, meeting_update: schemas.PhaseMeetingUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = db.query(models.PhaseMeeting).filter(models.PhaseMeeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    for key, value in meeting_update.model_dump(exclude_unset=True).items():
        if hasattr(meeting, key):
            setattr(meeting, key, value)
    db.commit()
    db.refresh(meeting)
    return {"id": meeting.id, "status": meeting.status, "title": meeting.title}

@router.delete("/products/{product_id}/meetings/{meeting_id}")
def delete_phase_meeting(product_id: int, meeting_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = db.query(models.PhaseMeeting).filter(models.PhaseMeeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    db.delete(meeting)
    db.commit()
    return {"message": "Meeting deleted"}


