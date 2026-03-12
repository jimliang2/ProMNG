from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pathlib import Path
from datetime import datetime

from app.core.database import engine, Base
from app.api import auth, products, projects, tasks, samples, approvals, misc, customers, users, documents, export, notifications

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ProMNG NPI Project Management API",
    description="ProMNG NPI project management API"
)

import os

allowed_origins = os.environ.get("CORS_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent.parent

@app.get("/")
def root():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/health")
def health_check():
    return {"status": "healthy"}


def migrate_db():
    """Handle SQLite schema migrations for existing databases."""
    from sqlalchemy import text
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        # Check if phase_id column exists in tasks table
        result = db.execute(text("PRAGMA table_info(tasks)")).fetchall()
        col_names = [r[1] for r in result]
        if "phase_id" not in col_names:
            db.execute(text("ALTER TABLE tasks ADD COLUMN phase_id INTEGER"))
            db.commit()
        # Check if phase_id column exists in projects table
        result2 = db.execute(text("PRAGMA table_info(projects)")).fetchall()
        col_names2 = [r[1] for r in result2]
        if "phase_id" not in col_names2:
            db.execute(text("ALTER TABLE projects ADD COLUMN phase_id INTEGER"))
            db.commit()
        # Check if task_id column exists in documents table
        result3 = db.execute(text("PRAGMA table_info(documents)")).fetchall()
        col_names3 = [r[1] for r in result3]
        if "task_id" not in col_names3:
            db.execute(text("ALTER TABLE documents ADD COLUMN task_id INTEGER REFERENCES tasks(id)"))
            db.commit()
        # Check if sort_order column exists in tasks table
        if "sort_order" not in col_names:
            db.execute(text("ALTER TABLE tasks ADD COLUMN sort_order INTEGER DEFAULT 0"))
            db.commit()
        # Check if approver_id column exists in approvals table
        result4 = db.execute(text("PRAGMA table_info(approvals)")).fetchall()
        col_names4 = [r[1] for r in result4]
        if "approver_id" not in col_names4:
            db.execute(text("ALTER TABLE approvals ADD COLUMN approver_id INTEGER REFERENCES users(id)"))
            db.commit()
        if "approved_at" not in col_names4:
            db.execute(text("ALTER TABLE approvals ADD COLUMN approved_at DATETIME"))
            db.commit()
        # Notification preference columns on users
        result5 = db.execute(text("PRAGMA table_info(users)")).fetchall()
        col_names5 = [r[1] for r in result5]
        if "notify_email" not in col_names5:
            db.execute(text("ALTER TABLE users ADD COLUMN notify_email BOOLEAN DEFAULT 1"))
            db.commit()
        if "notify_line" not in col_names5:
            db.execute(text("ALTER TABLE users ADD COLUMN notify_line BOOLEAN DEFAULT 0"))
            db.commit()
        if "line_user_id" not in col_names5:
            db.execute(text("ALTER TABLE users ADD COLUMN line_user_id VARCHAR(100)"))
            db.commit()
    except Exception as e:
        print(f"Migration error: {e}")
    finally:
        db.close()


def init_db():
    from app.core.database import SessionLocal
    from app.models import models
    import bcrypt

    db = SessionLocal()

    def ensure_user(username: str, password: str, full_name: str, department: str, role: str, email: str):
        existing = db.query(models.User).filter(models.User.username == username).first()
        if existing:
            return existing
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user = models.User(
            username=username,
            email=email,
            full_name=full_name,
            hashed_password=hashed,
            department=department,
            role=role,
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    import os
    default_pw = os.environ.get("DEFAULT_USER_PASSWORD", "ProMNG@2026!")
    u_admin = ensure_user("admin", default_pw, "System Admin", "Management", "admin", "admin@promng.local")
    u_pm = ensure_user("pm", default_pw, "Project Manager", "Project", "pm", "pm@promng.local")
    u_pjm = ensure_user("pjm", default_pw, "Program Manager", "Project", "pjm", "pjm@promng.local")
    u_lead = ensure_user("lead_eng", default_pw, "Lead Engineer", "Engineering", "lead_engineer", "lead@promng.local")
    u_eng = ensure_user("engineer", default_pw, "Engineer", "Engineering", "engineer", "engineer@promng.local")

    existing_permissions = db.query(models.Permission).first()
    if not existing_permissions:
        default_permissions = [
            {"feature": "Dashboard", "admin": True, "manager": True, "engineer": True, "member": True},
            {"feature": "Gantt", "admin": True, "manager": True, "engineer": True, "member": True},
            {"feature": "Products", "admin": True, "manager": True, "engineer": True, "member": False},
            {"feature": "Samples", "admin": True, "manager": True, "engineer": True, "member": False},
            {"feature": "Projects", "admin": True, "manager": True, "engineer": True, "member": False},
            {"feature": "Tasks", "admin": True, "manager": True, "engineer": True, "member": True},
            {"feature": "Resources", "admin": True, "manager": True, "engineer": False, "member": False},
            {"feature": "Approvals", "admin": True, "manager": True, "engineer": False, "member": False},
            {"feature": "Users", "admin": True, "manager": False, "engineer": False, "member": False},
            {"feature": "Permissions", "admin": True, "manager": False, "engineer": False, "member": False},
        ]
        for perm in default_permissions:
            db.add(models.Permission(**perm))
        db.commit()

    existing_products = db.query(models.Product).first()
    if not existing_products:
        default_products = [
            {
                "name": "WPC-100 無線充電", "type": "無線充電",
                "planned": 85, "actual": 70,
                "phases": [
                    {"phase": "P0", "planned_start": "2026-01-01", "planned_end": "2026-02-15", "actual_start": "2026-01-01", "actual_end": "2026-02-10"},
                    {"phase": "C0", "planned_start": "2026-02-16", "planned_end": "2026-04-01", "actual_start": "2026-02-11", "actual_end": "2026-03-25"},
                    {"phase": "P1", "planned_start": "2026-04-02", "planned_end": "2026-06-01", "actual_start": "2026-03-26", "actual_end": "2026-05-20"},
                    {"phase": "C1", "planned_start": "2026-06-02", "planned_end": "2026-08-01", "actual_start": "2026-05-21", "actual_end": "2026-07-15"},
                    {"phase": "P2", "planned_start": "2026-08-02", "planned_end": "2026-10-01", "actual_start": "2026-07-16", "actual_end": ""},
                ]
            },
            {
                "name": "HF-500 磁性元件", "type": "磁性元件",
                "planned": 60, "actual": 45,
                "phases": [
                    {"phase": "P1", "planned_start": "2026-02-01", "planned_end": "2026-04-01", "actual_start": "2026-02-01", "actual_end": "2026-03-20"},
                    {"phase": "C1", "planned_start": "2026-04-02", "planned_end": "2026-06-01", "actual_start": "2026-03-21", "actual_end": "2026-05-15"},
                    {"phase": "P2", "planned_start": "2026-06-02", "planned_end": "2026-08-01", "actual_start": "2026-05-16", "actual_end": ""},
                    {"phase": "C2", "planned_start": "2026-08-02", "planned_end": "2026-10-01", "actual_start": "", "actual_end": ""},
                    {"phase": "P3", "planned_start": "2026-10-02", "planned_end": "2026-12-01", "actual_start": "", "actual_end": ""},
                ]
            },
            {
                "name": "PSM-200 電源模組", "type": "電源模組",
                "planned": 40, "actual": 30,
                "phases": [
                    {"phase": "P0", "planned_start": "2026-03-01", "planned_end": "2026-04-15", "actual_start": "2026-03-01", "actual_end": "2026-04-10"},
                    {"phase": "C0", "planned_start": "2026-04-16", "planned_end": "2026-06-01", "actual_start": "2026-04-11", "actual_end": "2026-05-25"},
                    {"phase": "P1", "planned_start": "2026-06-02", "planned_end": "2026-08-01", "actual_start": "2026-05-26", "actual_end": ""},
                ]
            },
            {
                "name": "LED-400 LED驅動器", "type": "LED驅動",
                "planned": 30, "actual": 20,
                "phases": [
                    {"phase": "P0", "planned_start": "2026-04-01", "planned_end": "2026-05-15", "actual_start": "2026-04-01", "actual_end": "2026-05-10"},
                    {"phase": "C0", "planned_start": "2026-05-16", "planned_end": "2026-07-01", "actual_start": "2026-05-11", "actual_end": ""},
                    {"phase": "P1", "planned_start": "2026-07-02", "planned_end": "2026-09-01", "actual_start": "", "actual_end": ""},
                ]
            },
            {
                "name": "CMC-600 共模電感", "type": "磁性元件",
                "planned": 70, "actual": 55,
                "phases": [
                    {"phase": "P0", "planned_start": "2026-01-15", "planned_end": "2026-02-28", "actual_start": "2026-01-15", "actual_end": "2026-02-25"},
                    {"phase": "C0", "planned_start": "2026-03-01", "planned_end": "2026-04-15", "actual_start": "2026-02-26", "actual_end": "2026-04-10"},
                    {"phase": "P1", "planned_start": "2026-04-16", "planned_end": "2026-06-15", "actual_start": "2026-04-11", "actual_end": "2026-06-05"},
                    {"phase": "C1", "planned_start": "2026-06-16", "planned_end": "2026-08-01", "actual_start": "2026-06-06", "actual_end": "2026-07-20"},
                    {"phase": "P2", "planned_start": "2026-08-02", "planned_end": "2026-10-01", "actual_start": "2026-07-21", "actual_end": ""},
                    {"phase": "C2", "planned_start": "2026-10-02", "planned_end": "2026-11-15", "actual_start": "", "actual_end": ""},
                ]
            },
            {
                "name": "USB-C Hub Pro", "type": "Connectivity",
                "planned": 20, "actual": 10,
                "phases": [
                    {"phase": "P0", "planned_start": "2026-05-01", "planned_end": "2026-06-15", "actual_start": "2026-05-01", "actual_end": ""},
                ]
            },
        ]

        phase_map = {}  # product_name -> {phase_name: phase_record}
        for pd in default_products:
            prod = models.Product(
                name=pd["name"],
                type=pd["type"],
                status="active",
                planned_progress=pd["planned"],
                actual_progress=pd["actual"]
            )
            db.add(prod)
            db.commit()
            db.refresh(prod)

            phase_map[pd["name"]] = {}
            for ph in pd["phases"]:
                phase_rec = models.ProductPhaseRecord(
                    product_id=prod.id,
                    phase=ph["phase"],
                    planned_start=ph["planned_start"],
                    planned_end=ph["planned_end"],
                    actual_start=ph["actual_start"],
                    actual_end=ph["actual_end"]
                )
                db.add(phase_rec)
                db.commit()
                db.refresh(phase_rec)
                phase_map[pd["name"]][ph["phase"]] = phase_rec

        # Seed demo tasks and meetings for WPC-100
        wpc = db.query(models.Product).filter(models.Product.name == "WPC-100 無線充電").first()
        if wpc and not db.query(models.Task).filter(models.Task.product_id == wpc.id, models.Task.phase_id.isnot(None)).first():
            pm_user = db.query(models.User).filter(models.User.username == "pm").first()
            lead_user = db.query(models.User).filter(models.User.username == "lead_eng").first()
            eng_user = db.query(models.User).filter(models.User.username == "engineer").first()

            wpc_phases = phase_map.get("WPC-100 無線充電", {})

            # P0 tasks
            p0 = wpc_phases.get("P0")
            if p0:
                for t_data in [
                    {"title": "市場調研報告", "assignee_id": pm_user.id, "status": "done", "progress": 100},
                    {"title": "產品規格書撰寫", "assignee_id": lead_user.id, "status": "done", "progress": 100},
                    {"title": "競品分析", "assignee_id": eng_user.id, "status": "done", "progress": 100},
                    {"title": "成本預估", "assignee_id": pm_user.id, "status": "done", "progress": 100},
                ]:
                    db.add(models.Task(product_id=wpc.id, phase_id=p0.id, priority="high", created_at=datetime.utcnow(), **t_data))
                # P0 meetings
                db.add(models.PhaseMeeting(phase_id=p0.id, product_id=wpc.id, title="P0 Kick-off Meeting", meeting_date="2026-01-05", meeting_time="10:00", location="會議室A", attendees="PM, Lead Eng, Engineer", status="completed"))
                db.add(models.PhaseMeeting(phase_id=p0.id, product_id=wpc.id, title="市場需求確認會議", meeting_date="2026-01-20", meeting_time="14:00", location="會議室B", attendees="PM, PJM, Sales", status="completed"))

            # C0 tasks
            c0 = wpc_phases.get("C0")
            if c0:
                for t_data in [
                    {"title": "C0 Review 資料準備", "assignee_id": lead_user.id, "status": "done", "progress": 100},
                    {"title": "技術可行性評估", "assignee_id": eng_user.id, "status": "done", "progress": 100},
                    {"title": "初版電路設計", "assignee_id": eng_user.id, "status": "done", "progress": 100},
                ]:
                    db.add(models.Task(product_id=wpc.id, phase_id=c0.id, priority="high", created_at=datetime.utcnow(), **t_data))
                db.add(models.PhaseMeeting(phase_id=c0.id, product_id=wpc.id, title="C0 Gate Review", meeting_date="2026-03-20", meeting_time="09:00", location="會議室A", attendees="PM, PJM, Lead Eng, Engineer, Admin", status="completed"))

            # P1 tasks
            p1 = wpc_phases.get("P1")
            if p1:
                for t_data in [
                    {"title": "詳細電路設計", "assignee_id": eng_user.id, "status": "done", "progress": 100},
                    {"title": "PCB Layout", "assignee_id": eng_user.id, "status": "done", "progress": 100},
                    {"title": "BOM 表建立", "assignee_id": lead_user.id, "status": "done", "progress": 100},
                    {"title": "打樣申請", "assignee_id": pm_user.id, "status": "done", "progress": 100},
                ]:
                    db.add(models.Task(product_id=wpc.id, phase_id=p1.id, priority="medium", created_at=datetime.utcnow(), **t_data))
                db.add(models.PhaseMeeting(phase_id=p1.id, product_id=wpc.id, title="設計審查會議", meeting_date="2026-04-15", meeting_time="10:00", location="會議室A", attendees="Lead Eng, Engineer", status="completed"))

            # C1 tasks
            c1 = wpc_phases.get("C1")
            if c1:
                for t_data in [
                    {"title": "EVT 測試計畫", "assignee_id": lead_user.id, "status": "in_progress", "progress": 50},
                    {"title": "安規認證準備", "assignee_id": eng_user.id, "status": "todo", "progress": 0},
                    {"title": "Thermal 測試", "assignee_id": eng_user.id, "status": "in_progress", "progress": 50},
                ]:
                    db.add(models.Task(product_id=wpc.id, phase_id=c1.id, priority="high", created_at=datetime.utcnow(), **t_data))
                db.add(models.PhaseMeeting(phase_id=c1.id, product_id=wpc.id, title="C1 Gate Review", meeting_date="2026-07-10", meeting_time="09:00", location="會議室A", attendees="PM, PJM, Lead Eng, Engineer, Admin", status="scheduled"))

            # P2 tasks
            p2 = wpc_phases.get("P2")
            if p2:
                for t_data in [
                    {"title": "DVT 測試執行", "assignee_id": eng_user.id, "status": "todo", "progress": 0},
                    {"title": "量產治具開發", "assignee_id": lead_user.id, "status": "todo", "progress": 0},
                    {"title": "供應商評估", "assignee_id": pm_user.id, "status": "todo", "progress": 0},
                ]:
                    db.add(models.Task(product_id=wpc.id, phase_id=p2.id, priority="medium", created_at=datetime.utcnow(), **t_data))
                db.add(models.PhaseMeeting(phase_id=p2.id, product_id=wpc.id, title="DVT 進度追蹤會議", meeting_date="2026-08-15", meeting_time="14:00", location="會議室B", attendees="PM, Lead Eng, Engineer", status="scheduled"))

            db.commit()

    db.close()


app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(products.router, prefix="/api", tags=["Products"])
app.include_router(projects.router, prefix="/api", tags=["Projects"])
app.include_router(tasks.router, prefix="/api", tags=["Tasks"])
app.include_router(samples.router, prefix="/api", tags=["Samples"])
app.include_router(approvals.router, prefix="/api", tags=["Approvals"])
app.include_router(misc.router, prefix="/api", tags=["Misc"])
app.include_router(customers.router, prefix="/api", tags=["Customers"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(documents.router, prefix="/api", tags=["Documents"])
app.include_router(export.router, prefix="/api", tags=["Export"])
app.include_router(notifications.router, prefix="/api", tags=["Notifications"])


@app.on_event("startup")
def startup_event():
    migrate_db()
    init_db()
    # Start background notification scheduler
    _start_notification_scheduler()


def _start_notification_scheduler():
    """Run notification check every hour in a background thread."""
    import threading
    import time
    import logging

    logger = logging.getLogger(__name__)
    interval = int(os.environ.get("NOTIFY_INTERVAL_SECONDS", "3600"))  # default 1hr

    def _loop():
        while True:
            time.sleep(interval)
            try:
                from app.core.database import SessionLocal
                from app.services.notifications import check_and_send_notifications
                db = SessionLocal()
                try:
                    result = check_and_send_notifications(db)
                    logger.info("Scheduled notification check: %s", result)
                finally:
                    db.close()
            except Exception as e:
                logger.error("Notification scheduler error: %s", e)

    t = threading.Thread(target=_loop, daemon=True, name="notify-scheduler")
    t.start()
    logger.info("Notification scheduler started (interval=%ds)", interval)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
