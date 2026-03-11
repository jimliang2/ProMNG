from pydantic import BaseModel, field_validator, EmailStr
from datetime import datetime
from typing import Optional, List, Any

class UserBase(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: str
    department: Optional[str] = None
    role: str = "member"

    @field_validator('username')
    @classmethod
    def username_valid(cls, v):
        v = v.strip()
        if len(v) < 2 or len(v) > 50:
            raise ValueError('帳號長度需為 2-50 字元')
        return v

    @field_validator('full_name')
    @classmethod
    def full_name_valid(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 100:
            raise ValueError('姓名長度需為 1-100 字元')
        return v

class UserCreate(UserBase):
    email: Optional[EmailStr] = None
    password: str

    @field_validator('password')
    @classmethod
    def password_strength(cls, v):
        if len(v) < 6:
            raise ValueError('密碼長度至少 6 個字元')
        if len(v) > 128:
            raise ValueError('密碼長度不得超過 128 字元')
        return v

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
    refresh_token: Optional[str] = None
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

    @field_validator('name')
    @classmethod
    def name_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('產品名稱長度需為 1-200 字元')
        return v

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

    @field_validator('name')
    @classmethod
    def name_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('專案名稱長度需為 1-200 字元')
        return v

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

    @field_validator('title')
    @classmethod
    def title_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('任務標題長度需為 1-200 字元')
        return v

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

    @field_validator('name')
    @classmethod
    def name_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('樣品名稱長度需為 1-200 字元')
        return v

    @field_validator('quantity')
    @classmethod
    def quantity_positive(cls, v):
        if v < 1 or v > 999999:
            raise ValueError('數量需為 1-999999')
        return v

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

    @field_validator('title')
    @classmethod
    def title_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('簽核標題長度需為 1-200 字元')
        return v

    @field_validator('amount')
    @classmethod
    def amount_non_negative(cls, v):
        if v < 0:
            raise ValueError('金額不可為負數')
        return v

class ApprovalCreate(ApprovalBase):
    applicant_id: int

class ApprovalUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    approver_id: Optional[int] = None

class ApprovalResponse(ApprovalBase):
    id: int
    applicant_id: int
    approver_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    approver_name: Optional[str] = None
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
    total_tasks: int = 0
    overdue_tasks: int = 0

class PasswordChange(BaseModel):
    current_password: str
    new_password: str

    @field_validator('new_password')
    @classmethod
    def new_password_strength(cls, v):
        if len(v) < 6:
            raise ValueError('新密碼長度至少 6 個字元')
        if len(v) > 128:
            raise ValueError('新密碼長度不得超過 128 字元')
        return v

class ProfileUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    department: Optional[str] = None

class ActivityLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[int] = None
    details: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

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

class PhaseUpdate(BaseModel):
    planned_start_date: Optional[str] = None
    planned_end_date: Optional[str] = None
    actual_start_date: Optional[str] = None
    actual_end_date: Optional[str] = None
    content: Optional[str] = None

class PhaseTaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    assignee_id: Optional[int] = None
    priority: str = "medium"
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class PhaseTaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    predecessor_id: Optional[int] = None
    sort_order: Optional[int] = None

class PhaseProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    owner_id: Optional[int] = None

class PhaseProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    owner_id: Optional[int] = None

class TaskReorder(BaseModel):
    task_ids: List[int]

    class Config:
        from_attributes = True
