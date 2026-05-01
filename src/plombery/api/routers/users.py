from typing import List, Optional, Sequence
from fastapi import APIRouter, HTTPException, Depends, Request, Query
from pydantic import BaseModel, EmailStr

from plombery.api.authentication import NeedsAuth, get_current_user, get_user_team_id
from plombery.api.dependencies import PermissionRequired, require_team_context
from plombery.auth.permissions import Resource, Action
from plombery.auth.security import get_password_hash, verify_password
from plombery.database import models
from plombery.database.schemas import (
    User as UserSchema, UserCreate, UserUpdate, 
    UserPasswordUpdate, Role
)
from plombery.database.repository import (
    get_user, get_user_by_email, list_users, create_user, update_user, 
    delete_user, update_user_password, search_users,
    get_role, get_role_by_slug, add_user_to_role, remove_user_from_role,
    create_audit_log
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[NeedsAuth],
)


@router.get("/me", response_model=UserSchema)
def get_current_user_profile(
    user: models.User = Depends(get_current_user)
):
    return UserSchema.model_validate(user)


@router.put("/me/password")
def update_current_user_password(
    data: UserPasswordUpdate,
    user: models.User = Depends(get_current_user)
):
    if user.provider == "local":
        if not data.current_password:
            raise HTTPException(400, "Current password is required")
        if not user.password_hash or not verify_password(data.current_password, user.password_hash):
            raise HTTPException(400, "Current password is incorrect")
    
    new_hash = get_password_hash(data.new_password)
    update_user_password(user.id, new_hash)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="user",
            resource_id=str(user.id),
            description="User updated their password"
        ),
        user_id=user.id,
        team_id=user.team_id
    )
    
    return {"message": "Password updated successfully"}


@router.put("/me", response_model=UserSchema)
def update_current_user_profile(
    data: UserUpdate,
    user: models.User = Depends(get_current_user)
):
    if data.team_id and data.team_id != user.team_id:
        raise HTTPException(403, "Cannot change team")
    if data.is_active is not None:
        raise HTTPException(403, "Cannot change active status")
    
    updated_user = update_user(user.id, data)
    if not updated_user:
        raise HTTPException(404, "User not found")
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="user",
            resource_id=str(user.id),
            description="User updated their profile"
        ),
        user_id=user.id,
        team_id=user.team_id
    )
    
    return UserSchema.model_validate(updated_user)


@router.get("/", response_model=List[UserSchema])
def list_team_users(
    include_inactive: bool = Query(False, description="Include inactive users"),
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.READ))
):
    users = list_users(team_id=team_id, include_inactive=include_inactive)
    return [UserSchema.model_validate(u) for u in users]


@router.get("/search", response_model=List[UserSchema])
def search_team_users(
    q: str = Query(..., min_length=1),
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.READ))
):
    users = search_users(query=q, team_id=team_id)
    return [UserSchema.model_validate(u) for u in users]


@router.get("/{user_id}", response_model=UserSchema)
def get_user_by_id(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.READ))
):
    user = get_user(user_id, include_roles=True)
    if not user:
        raise HTTPException(404, "User not found")
    
    if user.team_id != team_id:
        raise HTTPException(404, "User not found")
    
    return UserSchema.model_validate(user)


@router.post("/", response_model=UserSchema)
def create_new_user(
    data: UserCreate,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.CREATE))
):
    existing = get_user_by_email(data.email)
    if existing:
        raise HTTPException(400, "Email already registered")
    
    password_hash = None
    if data.password:
        password_hash = get_password_hash(data.password)
    
    if not data.team_id:
        data.team_id = team_id
    elif data.team_id != team_id:
        raise HTTPException(403, "Cannot create user in another team")
    
    new_user = create_user(data, password_hash=password_hash)
    
    viewer_role = get_role_by_slug("viewer", team_id=team_id)
    if viewer_role:
        add_user_to_role(new_user.id, viewer_role.id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="create",
            resource="user",
            resource_id=str(new_user.id),
            description=f"Created user: {new_user.email}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return UserSchema.model_validate(new_user)


@router.put("/{user_id}", response_model=UserSchema)
def update_user_by_id(
    user_id: int,
    data: UserUpdate,
    current_user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.UPDATE))
):
    user = get_user(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    
    if user.team_id != team_id:
        raise HTTPException(404, "User not found")
    
    if data.team_id and data.team_id != team_id:
        raise HTTPException(403, "Cannot change user's team")
    
    updated_user = update_user(user_id, data)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="user",
            resource_id=str(user_id),
            description=f"Updated user: {user.email}"
        ),
        user_id=current_user.id,
        team_id=team_id
    )
    
    return UserSchema.model_validate(updated_user)


@router.delete("/{user_id}")
def delete_user_by_id(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.USER, Action.DELETE))
):
    if user_id == current_user.id:
        raise HTTPException(400, "Cannot delete yourself")
    
    user = get_user(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    
    if user.team_id != team_id:
        raise HTTPException(404, "User not found")
    
    delete_user(user_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="delete",
            resource="user",
            resource_id=str(user_id),
            description=f"Deleted user: {user.email}"
        ),
        user_id=current_user.id,
        team_id=team_id
    )
    
    return {"message": "User deleted successfully"}


@router.post("/{user_id}/roles/{role_id}")
def assign_role_to_user(
    user_id: int,
    role_id: int,
    current_user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    user = get_user(user_id)
    if not user or user.team_id != team_id:
        raise HTTPException(404, "User not found")
    
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    if role.team_id and role.team_id != team_id:
        raise HTTPException(404, "Role not found")
    
    add_user_to_role(user_id, role_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="user",
            resource_id=str(user_id),
            description=f"Assigned role '{role.name}' to user: {user.email}"
        ),
        user_id=current_user.id,
        team_id=team_id
    )
    
    return {"message": "Role assigned successfully"}


@router.delete("/{user_id}/roles/{role_id}")
def remove_role_from_user(
    user_id: int,
    role_id: int,
    current_user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.ROLE, Action.UPDATE))
):
    user = get_user(user_id)
    if not user or user.team_id != team_id:
        raise HTTPException(404, "User not found")
    
    role = get_role(role_id)
    if not role:
        raise HTTPException(404, "Role not found")
    
    remove_user_from_role(user_id, role_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="user",
            resource_id=str(user_id),
            description=f"Removed role '{role.name}' from user: {user.email}"
        ),
        user_id=current_user.id,
        team_id=team_id
    )
    
    return {"message": "Role removed successfully"}


from plombery.database.schemas import AuditLogCreate
