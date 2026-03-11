from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Any

class UserBase(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: str
    department: Optional[str] = None
    role: str = "member"

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None

class UserResponse(UserBase):
    id: int
    is_active: Optional[bool] = True
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class UserWithWorkload(UserResponse):
    role_name: str
    workload: int
    dept: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class ProductPhaseSchema(BaseModel):
    id: int
    phase: str
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None
    actual_start: Optional[str] = None
    actual_end: Optional[str] = None
    status: str
    content: Optional[str] = None
    
    class Config:
        from_attributes = True

class ProductBase(BaseModel):
    name: str
    type: Optional[str] = None
    description: Optional[str] = None

class ProductCreate(ProductBase):
    pm_id: Optional[int] = None
    pjm_id: Optional[int] = None
    rd_id: Optional[int] = None

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    planned_progress: Optional[int] = None
    actual_progress: Optional[int] = None
    pm_id: Optional[int] = None
    pjm_id: Optional[int] = None
    rd_id: Optional[int] = None

class ProductPhaseDetail(BaseModel):
    id: int
    name: str
    planned_start_date: Optional[str] = None
    planned_end_date: Optional[str] = None
    actual_start_date: Optional[str] = None
    actual_end_date: Optional[str] = None
    content: Optional[str] = None

class ProductResponse(ProductBase):
    id: int
    status: str
    planned_progress: int
    actual_progress: int
    planned: int = 0
    actual: int = 0
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    created_at: datetime
    phases: List[str] = []
    phases_detail: List[ProductPhaseDetail] = []
    pm_id: Optional[int] = None
    pjm_id: Optional[int] = None
    rd_id: Optional[int] = None
    pm_name: Optional[str] = None
    pjm_name: Optional[str] = None
    rd_name: Optional[str] = None
    schedule_planned_start: Optional[str] = None
    schedule_planned_end: Optional[str] = None
    schedule_actual_start: Optional[str] = None
    schedule_actual_end: Optional[str] = None
    schedule_status: Optional[str] = None
    schedule_delta: Optional[int] = None
    
    class Config:
        from_attributes = True

class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    product_id: Optional[int] = None
    phase_id: Optional[int] = None
    owner_id: Optional[int] = None

class ProjectCreate(ProjectBase):
    pass

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None

class ProjectResponse(ProjectBase):
    id: int
    status: str
    progress: int
    phase_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    project_id: Optional[int] = None
    product_id: Optional[int] = None
    phase_id: Optional[int] = None
    assignee_id: Optional[int] = None
    priority: str = "medium"

class TaskCreate(TaskBase):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class TaskResponse(TaskBase):
    id: int
    status: str
    progress: int
    phase_id: Optional[int] = None
    due_date: Optional[datetime] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class SampleRequestBase(BaseModel):
    name: str
    product_id: int
    customer_id: Optional[int] = None
    quantity: int = 1
    specifications: Optional[str] = None
    delivery_date: Optional[datetime] = None

class SampleRequestCreate(SampleRequestBase):
    requester_id: int

class SampleRequestUpdate(BaseModel):
    status: Optional[str] = None

class SampleRequestResponse(SampleRequestBase):
    id: int
    sample_no: str
    requester_id: int
    status: str
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class ApprovalBase(BaseModel):
    title: str
    type: str
    description: Optional[str] = None
    amount: float = 0

class ApprovalCreate(ApprovalBase):
    applicant_id: int

class ApprovalUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None

class ApprovalResponse(ApprovalBase):
    id: int
    applicant_id: int
    status: str
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class DocumentResponse(BaseModel):
    id: int
    product_id: int
    phase_id: Optional[int] = None
    task_id: Optional[int] = None
    uploader_id: Optional[int] = None
    filename: str
    original_name: str
    file_size: int = 0
    mime_type: Optional[str] = None
    category: str = "general"
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class PermissionSchema(BaseModel):
    id: int
    feature: str
    admin: bool
    manager: bool
    engineer: bool
    member: bool
    
    class Config:
        from_attributes = True

class PermissionUpdate(BaseModel):
    feature: str
    admin: bool
    manager: bool
    engineer: bool
    member: bool

class DashboardStats(BaseModel):
    total_products: int
    total_sample_requests: int
    total_projects: int
    pending_approvals: int
    completed_tasks: int
    delayed_products: int

class ProductPhaseCreate(BaseModel):
    product_id: int
    phase: str
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None
    actual_start: Optional[str] = None
    actual_end: Optional[str] = None
    status: str = "pending"
    content: Optional[str] = None


class PhaseMeetingCreate(BaseModel):
    title: str
    description: Optional[str] = None
    meeting_date: Optional[str] = None
    meeting_time: Optional[str] = None
    location: Optional[str] = None
    attendees: Optional[str] = None

class PhaseMeetingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    meeting_date: Optional[str] = None
    meeting_time: Optional[str] = None
    location: Optional[str] = None
    attendees: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None

class PhaseMeetingResponse(BaseModel):
    id: int
    phase_id: int
    product_id: int
    title: str
    description: Optional[str] = None
    meeting_date: Optional[str] = None
    meeting_time: Optional[str] = None
    location: Optional[str] = None
    attendees: Optional[str] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
