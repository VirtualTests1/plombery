from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel

from plombery.api.authentication import NeedsAuth, get_current_user
from plombery.api.dependencies import PermissionRequired, require_team_context
from plombery.auth.permissions import Resource, Action
from plombery.database import models
from plombery.database.schemas import AuditLog as AuditLogSchema
from plombery.database.repository import list_audit_logs, get_audit_log


router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Logs"],
    dependencies=[NeedsAuth],
)


@router.get("/", response_model=List[AuditLogSchema])
def list_team_audit_logs(
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    action: Optional[str] = Query(None, description="Filter by action"),
    resource: Optional[str] = Query(None, description="Filter by resource type"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of logs to return"),
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.AUDIT_LOG, Action.READ))
):
    logs = list_audit_logs(
        team_id=team_id,
        user_id=user_id,
        action=action,
        resource=resource,
        limit=limit
    )
    return [AuditLogSchema.model_validate(log) for log in logs]


@router.get("/{log_id}", response_model=AuditLogSchema)
def get_audit_log_by_id(
    log_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.AUDIT_LOG, Action.READ))
):
    log = get_audit_log(log_id)
    if not log:
        raise HTTPException(404, "Audit log not found")
    
    if log.team_id and log.team_id != team_id:
        raise HTTPException(404, "Audit log not found")
    
    return AuditLogSchema.model_validate(log)


@router.get("/actions/")
def get_available_actions():
    return {
        "actions": [
            "create",
            "read",
            "update",
            "delete",
            "run",
            "login",
            "logout",
            "export",
            "import"
        ]
    }


@router.get("/resources/")
def get_available_resources():
    return {
        "resources": [
            "team",
            "user",
            "role",
            "permission",
            "pipeline",
            "visual_pipeline",
            "run",
            "trigger",
            "audit_log"
        ]
    }
