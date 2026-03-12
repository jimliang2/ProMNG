import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.core.database import Base

class UserRole(str, enum.Enum):
    admin = "admin"
    manager = "manager"
    engineer = "engineer"
    member = "member"

class ProductPhase(str, enum.Enum):
    Design = "Design"
    EVT = "EVT"
    DVT = "DVT"
    PVT = "PVT"
    MP = "MP"

class ProjectStatus(str, enum.Enum):
    planning = "planning"
    active = "active"
    completed = "completed"
    suspended = "suspended"

class TaskStatus(str, enum.Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"

class SampleStatus(str, enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"

class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True)
    full_name = Column(String(100), nullable=False)
    hashed_password = Column(String(200), nullable=False)
    department = Column(String(50))
    role = Column(String(20), default="member")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    projects = relationship("Project", back_populates="owner_user")
    tasks = relationship("Task", back_populates="assignee_user")
    approvals = relationship("Approval", back_populates="applicant_user", foreign_keys="[Approval.applicant_id]")
    samples = relationship("SampleRequest", back_populates="requester_user")

    # Notification preferences
    notify_email = Column(Boolean, default=True)
    notify_line = Column(Boolean, default=False)
    line_user_id = Column(String(100), nullable=True)

class Product(Base):
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    type = Column(String(50))
    description = Column(Text)
    status = Column(String(20), default="planning")
    planned_progress = Column(Integer, default=0)
    actual_progress = Column(Integer, default=0)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    pm_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    pjm_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    rd_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    pm_user = relationship("User", foreign_keys=[pm_id])
    pjm_user = relationship("User", foreign_keys=[pjm_id])
    rd_user = relationship("User", foreign_keys=[rd_id])
    projects = relationship("Project", back_populates="product")
    tasks = relationship("Task", back_populates="product")
    sample_requests = relationship("SampleRequest", back_populates="product")
    phases = relationship("ProductPhaseRecord", back_populates="product")
    meetings = relationship("PhaseMeeting", back_populates="product")
    documents = relationship("Document", back_populates="product")

class ProductPhaseRecord(Base):
    __tablename__ = "product_phases"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    phase = Column(String(10))
    planned_start = Column(String(20))
    planned_end = Column(String(20))
    actual_start = Column(String(20))
    actual_end = Column(String(20))
    status = Column(String(20), default="pending")
    content = Column(Text)

    product = relationship("Product", back_populates="phases")
    tasks = relationship("Task", back_populates="phase")
    meetings = relationship("PhaseMeeting", back_populates="phase")
    phase_projects = relationship("Project", back_populates="phase")
    documents = relationship("Document", back_populates="phase")

class Project(Base):
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    product_id = Column(Integer, ForeignKey("products.id"))
    phase_id = Column(Integer, ForeignKey("product_phases.id"), nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id"))
    status = Column(String(20), default="planning")
    progress = Column(Integer, default=0)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    product = relationship("Product", back_populates="projects")
    phase = relationship("ProductPhaseRecord", back_populates="phase_projects")
    owner_user = relationship("User", back_populates="projects")
    tasks = relationship("Task", back_populates="project")

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    phase_id = Column(Integer, ForeignKey("product_phases.id"), nullable=True)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String(20), default="todo")
    progress = Column(Integer, default=0)
    priority = Column(String(20), default="medium")
    due_date = Column(DateTime)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    predecessor_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="tasks")
    product = relationship("Product", back_populates="tasks")
    phase = relationship("ProductPhaseRecord", back_populates="tasks")
    assignee_user = relationship("User", back_populates="tasks")
    predecessor = relationship("Task", remote_side=[id], foreign_keys=[predecessor_id])
    documents = relationship("Document", back_populates="task")

class SampleRequest(Base):
    __tablename__ = "sample_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    sample_no = Column(String(50), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"))
    requester_id = Column(Integer, ForeignKey("users.id"))
    quantity = Column(Integer, default=1)
    specifications = Column(Text)
    delivery_date = Column(DateTime)
    status = Column(String(20), default="pending")
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    product = relationship("Product", back_populates="sample_requests")
    requester_user = relationship("User", back_populates="samples")
    customer = relationship("Customer", back_populates="sample_requests")

class Approval(Base):
    __tablename__ = "approvals"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    type = Column(String(50))
    description = Column(Text)
    applicant_id = Column(Integer, ForeignKey("users.id"))
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="pending")
    amount = Column(Float, default=0)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    applicant_user = relationship("User", foreign_keys=[applicant_id], back_populates="approvals")
    approver_user = relationship("User", foreign_keys=[approver_id])

class Permission(Base):
    __tablename__ = "permissions"
    
    id = Column(Integer, primary_key=True, index=True)
    feature = Column(String(50), unique=True)
    admin = Column(Boolean, default=False)
    manager = Column(Boolean, default=False)
    engineer = Column(Boolean, default=False)
    member = Column(Boolean, default=False)

class ActivityLog(Base):
    __tablename__ = "activity_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(100))
    entity_type = Column(String(50))
    entity_id = Column(Integer)
    details = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")

class Customer(Base):
    __tablename__ = "customers"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    company_name = Column(String(200))
    contact_person = Column(String(100))
    email = Column(String(100))
    phone = Column(String(50))
    address = Column(Text)
    country = Column(String(50))
    customer_type = Column(String(50))
    status = Column(String(20), default="active")
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    quotes = relationship("Quote", back_populates="customer")
    sample_requests = relationship("SampleRequest", back_populates="customer")

class Quote(Base):
    __tablename__ = "quotes"
    
    id = Column(Integer, primary_key=True, index=True)
    quote_no = Column(String(50), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer, default=1000)
    unit_price = Column(Float, default=0)
    total_amount = Column(Float, default=0)
    currency = Column(String(10), default="USD")
    valid_until = Column(DateTime)
    status = Column(String(20), default="draft")
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    customer = relationship("Customer", back_populates="quotes")
    product = relationship("Product")

class PhaseMeeting(Base):
    __tablename__ = "phase_meetings"

    id = Column(Integer, primary_key=True, index=True)
    phase_id = Column(Integer, ForeignKey("product_phases.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    title = Column(String(200), nullable=False)
    description = Column(Text)
    meeting_date = Column(String(20))
    meeting_time = Column(String(10))
    location = Column(String(200))
    attendees = Column(Text)
    status = Column(String(20), default="scheduled")
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    phase = relationship("ProductPhaseRecord", back_populates="meetings")
    product = relationship("Product", back_populates="meetings")

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    phase_id = Column(Integer, ForeignKey("product_phases.id"), nullable=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    uploader_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    file_size = Column(Integer, default=0)
    mime_type = Column(String(100))
    category = Column(String(50), default="general")
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="documents")
    phase = relationship("ProductPhaseRecord", back_populates="documents")
    task = relationship("Task", back_populates="documents")
    uploader = relationship("User")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    category = Column(String(50))       # overdue_task, pending_approval, sample_deadline
    title = Column(String(200))
    message = Column(Text)
    channel = Column(String(20))        # in_app, email, line
    success = Column(Boolean, default=True)
    is_read = Column(Boolean, default=False)
    entity_type = Column(String(50))    # task, approval, sample
    entity_id = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
