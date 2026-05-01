from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel

from plombery.api.authentication import NeedsAuth, get_current_user
from plombery.api.dependencies import PermissionRequired, require_team_context
from plombery.auth.permissions import Resource, Action
from plombery.database import models
from plombery.database.schemas import (
    Role as RoleSchema, RoleCreate, RoleUpdate,
    Permission as PermissionSchema, AuditLogCreate
)
from plombery.database.repository import (
    get_role, get_role_by_slug, list_roles, create_role, update_role, delete_role,
    list_permissions, get_permission, get_permission_by_slug,
    add_permission_to_role, remove_permission_from_role,
    create_audit_log
)


router = APIRouter(
    prefix="/roles",
    tags=["Roles"],
    dependencies=[NeedsAuth],
)


@router.get("/", response_model=List[RoleSchema])
def list_team_roles(
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.READ))
):
    roles = list_roles(team_id=team_id)
    return [RoleSchema.model_validate(r) for r in roles]


@router.get("/permissions", response_model=List[PermissionSchema])
def list_all_permissions(
    user: models.User = Depends(get_current_user),
    permissions: set = Depends(PermissionRequired(Resource.PERMISSION, Action.READ))
):
    perms = list_permissions()
    return [PermissionSchema.model_validate(p) for p in perms]


@router.get("/{role_id}", response_model=RoleSchema)
def get_role_by_id(
    role_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.READ))
):
    role = get_role(role_id, include_permissions=True)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    if role.is_system and not role.team_id:
        return RoleSchema.model_validate(role)
    
    return RoleSchema.model_validate(role)


@router.post("/", response_model=RoleSchema)
def create_new_role(
    data: RoleCreate,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.CREATE))
):
    if not data.team_id:
        data.team_id = team_id
    elif data.team_id != team_id:
        raise HTTPException(403, "Cannot create role in another team")
    
    existing = get_role_by_slug(data.slug, team_id=team_id)
    if existing:
        raise HTTPException(400, "Role with this slug already exists")
    
    role = create_role(data)
    
    create_audit_log(
        data=AuditLogCreate(
            action="create",
            resource="role",
            resource_id=str(role.id),
            description=f"Created role: {role.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return RoleSchema.model_validate(role)


@router.put("/{role_id}", response_model=RoleSchema)
def update_role_by_id(
    role_id: int,
    data: RoleUpdate,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.is_system:
        raise HTTPException(400, "Cannot modify system roles")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    updated_role = update_role(role_id, data)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="role",
            resource_id=str(role_id),
            description=f"Updated role: {role.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return RoleSchema.model_validate(updated_role)


@router.delete("/{role_id}")
def delete_role_by_id(
    role_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.DELETE))
):
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.is_system:
        raise HTTPException(400, "Cannot delete system roles")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    role_name = role.name
    delete_role(role_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="delete",
            resource="role",
            resource_id=str(role_id),
            description=f"Deleted role: {role_name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {"message": "Role deleted successfully"}


@router.post("/{role_id}/permissions/{permission_id}")
def add_permission_to_role_by_id(
    role_id: int,
    permission_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.is_system:
        raise HTTPException(400, "Cannot modify system roles")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    permission = get_permission(permission_id)
    if not permission:
        raise HTTPException(404, "Permission not found")
    
    add_permission_to_role(role_id, permission_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="role",
            resource_id=str(role_id),
            description=f"Added permission '{permission.name}' to role: {role.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {"message": "Permission added to role successfully"}


@router.delete("/{role_id}/permissions/{permission_id}")
def remove_permission_from_role_by_id(
    role_id: int,
    permission_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.is_system:
        raise HTTPException(400, "Cannot modify system roles")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    permission = get_permission(permission_id)
    if not permission:
        raise HTTPException(404, "Permission not found")
    
    remove_permission_from_role(role_id, permission_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="role",
            resource_id=str(role_id),
            description=f"Removed permission '{permission.name}' from role: {role.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {"message": "Permission removed from role successfully"}


@router.post("/{role_id}/permissions")
def batch_add_permissions_to_role(
    role_id: int,
    permission_ids: List[int],
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.is_system:
        raise HTTPException(400, "Cannot modify system roles")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    for perm_id in permission_ids:
        add_permission_to_role(role_id, perm_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="role",
            resource_id=str(role_id),
            description=f"Batch added {len(permission_ids)} permissions to role: {role.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {"message": f"Added {len(permission_ids)} permissions successfully"}
