from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, EmailStr


class PipelineRunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskRun(BaseModel):
    task_id: str
    status: PipelineRunStatus = PipelineRunStatus.PENDING
    duration: float = 0
    has_output: bool = False

    class Config:
        from_attributes = True


class PipelineRunBase(BaseModel):
    pipeline_id: str
    trigger_id: str
    status: PipelineRunStatus
    start_time: datetime
    tasks_run: List[TaskRun] = Field(default_factory=list)
    input_params: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None

    class Config:
        from_attributes = True


class PipelineRun(PipelineRunBase):
    id: int
    duration: float
    team_id: Optional[int] = None
    triggered_by: Optional[int] = None


class PipelineRunCreate(PipelineRunBase):
    pass


class TeamBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class TeamCreate(TeamBase):
    pass


class TeamUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class Team(TeamBase):
    id: int
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserBase(BaseModel):
    email: EmailStr
    username: Optional[str] = Field(None, max_length=100)
    name: Optional[str] = Field(None, max_length=255)
    avatar_url: Optional[str] = None


class UserCreate(UserBase):
    password: Optional[str] = Field(None, min_length=6)
    team_id: Optional[int] = None


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, max_length=100)
    name: Optional[str] = Field(None, max_length=255)
    avatar_url: Optional[str] = None
    is_active: Optional[bool] = None
    team_id: Optional[int] = None


class UserPasswordUpdate(BaseModel):
    current_password: Optional[str] = None
    new_password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    name: Optional[str] = None
    username: Optional[str] = None


class User(UserBase):
    id: int
    team_id: Optional[int] = None
    provider: str = "local"
    provider_id: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    roles: List["Role"] = Field(default_factory=list)

    class Config:
        from_attributes = True


class RoleBase(BaseModel):
    name: str = Field(..., max_length=100)
    slug: str = Field(..., max_length=100)
    description: Optional[str] = None


class RoleCreate(RoleBase):
    team_id: Optional[int] = None


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None


class Role(RoleBase):
    id: int
    team_id: Optional[int] = None
    is_system: bool = False
    created_at: datetime
    updated_at: datetime
    permissions: List["Permission"] = Field(default_factory=list)

    class Config:
        from_attributes = True


class PermissionBase(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    resource: str
    action: str


class PermissionCreate(PermissionBase):
    pass


class Permission(PermissionBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class UserRoleBase(BaseModel):
    user_id: int
    role_id: int


class UserRoleCreate(UserRoleBase):
    pass


class UserRole(UserRoleBase):
    id: int
    assigned_at: datetime

    class Config:
        from_attributes = True


class PipelinePermissionBase(BaseModel):
    pipeline_id: str
    pipeline_type: str = "visual"
    user_id: Optional[int] = None
    role_id: Optional[int] = None
    permission: str


class PipelinePermissionCreate(PipelinePermissionBase):
    pass


class PipelinePermission(PipelinePermissionBase):
    id: int
    team_id: int
    created_at: datetime
    created_by: Optional[int] = None

    class Config:
        from_attributes = True


class AuditLogBase(BaseModel):
    action: str
    resource: str
    resource_id: Optional[str] = None
    description: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class AuditLogCreate(AuditLogBase):
    pass


class AuditLog(AuditLogBase):
    id: int
    team_id: Optional[int] = None
    user_id: Optional[int] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class NodePosition(BaseModel):
    x: float
    y: float


class NodeData(BaseModel):
    label: str
    node_type: str
    config: Dict[str, Any] = Field(default_factory=dict)


class CanvasNode(BaseModel):
    id: str
    type: str
    position: NodePosition
    data: NodeData


class CanvasEdge(BaseModel):
    id: str
    source: str
    target: str
    source_handle: Optional[str] = None
    target_handle: Optional[str] = None
    animated: bool = False


class TriggerConfig(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    schedule: Optional[str] = None
    paused: bool = False
    params: Optional[Dict[str, Any]] = None


class VisualPipelineBase(BaseModel):
    pipeline_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    description: Optional[str] = None
    nodes: List[CanvasNode] = Field(default_factory=list)
    edges: List[CanvasEdge] = Field(default_factory=list)
    params_schema: Optional[Dict[str, Any]] = None
    triggers: List[TriggerConfig] = Field(default_factory=list)
    is_active: bool = True


class VisualPipelineCreate(VisualPipelineBase):
    pass


class VisualPipelineUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    nodes: Optional[List[CanvasNode]] = None
    edges: Optional[List[CanvasEdge]] = None
    params_schema: Optional[Dict[str, Any]] = None
    triggers: Optional[List[TriggerConfig]] = None
    is_active: Optional[bool] = None


class VisualPipeline(VisualPipelineBase):
    id: int
    team_id: int
    version: int
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VisualPipelineExport(BaseModel):
    pipeline_id: str
    name: str
    description: Optional[str] = None
    nodes: List[CanvasNode]
    edges: List[CanvasEdge]
    params_schema: Optional[Dict[str, Any]] = None
    triggers: List[TriggerConfig]
    exported_at: datetime
    version: str = "1.0"


class ValidationError(BaseModel):
    type: str
    message: str
    node_id: Optional[str] = None
    edge_id: Optional[str] = None


class ValidationResult(BaseModel):
    valid: bool
    errors: List[ValidationError] = Field(default_factory=list)
    warnings: List[ValidationError] = Field(default_factory=list)


User.model_rebuild()
Role.model_rebuild()
