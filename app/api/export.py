import csv
import io
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from sqlalchemy.orm import joinedload

from app.core.database import get_db
from app.models import models
from app.api.auth import get_current_user

router = APIRouter()


def _csv_response(rows: list[dict], filename: str):
    if not rows:
        rows = [{}]
    output = io.StringIO()
    output.write('\ufeff')  # BOM for Excel UTF-8
    writer = csv.DictWriter(output, fieldnames=rows[0].keys() if rows[0] else [])
    writer.writeheader()
    writer.writerows(rows)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/export/products")
def export_products(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    products = db.query(models.Product).all()
    rows = []
    for p in products:
        rows.append({
            "ID": p.id,
            "產品名稱": p.name,
            "類型": p.type or "",
            "狀態": p.status,
            "計畫進度%": p.planned_progress,
            "實際進度%": p.actual_progress,
            "建立時間": str(p.created_at or ""),
        })
    return _csv_response(rows, "products.csv")


@router.get("/export/tasks")
def export_tasks(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    tasks = db.query(models.Task).options(joinedload(models.Task.assignee_user), joinedload(models.Task.product)).all()
    rows = []
    for t in tasks:
        rows.append({
            "ID": t.id,
            "標題": t.title,
            "狀態": t.status,
            "進度%": t.progress,
            "優先級": t.priority,
            "負責人": t.assignee_user.full_name if t.assignee_user else "",
            "產品": t.product.name if t.product else "",
            "開始日期": str(t.start_date or ""),
            "結束日期": str(t.end_date or ""),
            "建立時間": str(t.created_at or ""),
        })
    return _csv_response(rows, "tasks.csv")


@router.get("/export/projects")
def export_projects(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = db.query(models.Project).options(joinedload(models.Project.owner_user)).all()
    rows = []
    for p in projects:
        rows.append({
            "ID": p.id,
            "專案名稱": p.name,
            "狀態": p.status,
            "進度%": p.progress,
            "負責人": p.owner_user.full_name if p.owner_user else "",
            "建立時間": str(p.created_at or ""),
        })
    return _csv_response(rows, "projects.csv")


@router.get("/export/samples")
def export_samples(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    samples = db.query(models.SampleRequest).options(joinedload(models.SampleRequest.requester_user), joinedload(models.SampleRequest.product)).all()
    rows = []
    for s in samples:
        rows.append({
            "ID": s.id,
            "樣品編號": s.sample_no,
            "名稱": s.name,
            "產品": s.product.name if s.product else "",
            "申請人": s.requester_user.full_name if s.requester_user else "",
            "數量": s.quantity,
            "狀態": s.status,
            "交期": str(s.delivery_date or ""),
            "建立時間": str(s.created_at or ""),
        })
    return _csv_response(rows, "samples.csv")


@router.get("/export/approvals")
def export_approvals(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    approvals = db.query(models.Approval).options(
        joinedload(models.Approval.applicant_user),
        joinedload(models.Approval.approver_user)
    ).all()
    rows = []
    for a in approvals:
        rows.append({
            "ID": a.id,
            "標題": a.title,
            "類型": a.type or "",
            "狀態": a.status,
            "金額": a.amount,
            "申請人": a.applicant_user.full_name if a.applicant_user else "",
            "審核者": a.approver_user.full_name if a.approver_user else "",
            "審核時間": str(a.approved_at or ""),
            "建立時間": str(a.created_at or ""),
        })
    return _csv_response(rows, "approvals.csv")
