import os
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.models import models
from app.schemas import schemas
from app.api.auth import get_current_user

router = APIRouter()

UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", str(Path(__file__).parent.parent.parent / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.csv', '.png', '.jpg', '.jpeg', '.zip', '.rar'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


@router.get("/products/{product_id}/documents", response_model=List[schemas.DocumentResponse])
def get_product_documents(product_id: int, phase_id: Optional[int] = None, task_id: Optional[int] = None, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(models.Document).filter(models.Document.product_id == product_id)
    if phase_id is not None:
        query = query.filter(models.Document.phase_id == phase_id)
    if task_id is not None:
        query = query.filter(models.Document.task_id == task_id)
    return query.order_by(models.Document.created_at.desc()).all()


@router.post("/products/{product_id}/documents", response_model=schemas.DocumentResponse)
async def upload_document(
    product_id: int,
    file: UploadFile = File(...),
    phase_id: Optional[int] = Form(None),
    task_id: Optional[int] = Form(None),
    category: str = Form("general"),
    description: str = Form(""),
    uploader_id: Optional[int] = Form(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Validate file extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支援的檔案類型: {ext}")

    # Stream file to disk with size limit check
    unique_name = f"{uuid.uuid4().hex}{ext}"
    product_dir = UPLOAD_DIR / str(product_id)
    product_dir.mkdir(exist_ok=True)
    file_path = product_dir / unique_name

    file_size = 0
    try:
        with open(file_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                file_size += len(chunk)
                if file_size > MAX_FILE_SIZE:
                    f.close()
                    os.remove(file_path)
                    raise HTTPException(status_code=400, detail="檔案大小超過 50MB 限制")
                f.write(chunk)
    except HTTPException:
        raise
    except Exception:
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(status_code=500, detail="檔案上傳失敗")

    doc = models.Document(
        product_id=product_id,
        phase_id=phase_id,
        task_id=task_id,
        uploader_id=uploader_id,
        filename=unique_name,
        original_name=file.filename,
        file_size=file_size,
        mime_type=file.content_type,
        category=category,
        description=description
    )
    db.add(doc)
    try:
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(status_code=500, detail="儲存文件記錄失敗")
    return doc


PREVIEWABLE_TYPES = {
    'application/pdf', 'image/png', 'image/jpeg', 'image/jpg', 'image/gif',
    'text/plain', 'text/csv',
}

@router.get("/documents/{doc_id}/download")
def download_document(doc_id: int, inline: bool = False, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = UPLOAD_DIR / str(doc.product_id) / doc.filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    mime = doc.mime_type or "application/octet-stream"
    # If inline requested and file type is previewable, open in browser
    if inline and mime in PREVIEWABLE_TYPES:
        from starlette.responses import Response
        with open(file_path, "rb") as f:
            content = f.read()
        return Response(
            content=content,
            media_type=mime,
            headers={"Content-Disposition": f'inline; filename="{doc.original_name}"'}
        )

    return FileResponse(
        path=str(file_path),
        filename=doc.original_name,
        media_type=mime
    )


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete file from disk
    file_path = UPLOAD_DIR / str(doc.product_id) / doc.filename
    if file_path.exists():
        os.remove(file_path)

    db.delete(doc)
    db.commit()
    return {"ok": True}
