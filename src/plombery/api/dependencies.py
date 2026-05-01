from typing import Optional, List, Set
from fastapi import Depends, HTTPException, Request
from functools import wraps

from plombery.api.authentication import get_current_user, get_user_team_id, get_user_permission_slugs
from plombery.database import models
from plombery.auth.permissions import Resource, Action, build_permission_slug


async def get_optional_user(request: Request) -> Optional[models.User]:
    return await get_current_user(request)


async def require_team_context(user: Optional[models.User] = Depends(get_current_user)) -> int:
    if not user:
        raise HTTPException(401, "Authentication required")
    
    team_id = get_user_team_id(user)
    if not team_id:
        raise HTTPException(403, "User is not associated with any team")
    
    return team_id


class PermissionRequired:
    def __init__(self, resource: Resource, action: Action):
        self.required_permission = build_permission_slug(resource.value, action.value)
    
    def __call__(self, user: Optional[models.User] = Depends(get_current_user)) -> Set[str]:
        if not user:
            raise HTTPException(401, "Authentication required")
        
        user_permissions = get_user_permission_slugs(user)
        
        if self.required_permission not in user_permissions:
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: requires {self.required_permission}"
            )
        
        return user_permissions


class AnyPermissionRequired:
    def __init__(self, permissions: List[str]):
        self.required_permissions = permissions
    
    def __call__(self, user: Optional[models.User] = Depends(get_current_user)) -> Set[str]:
        if not user:
            raise HTTPException(401, "Authentication required")
        
        user_permissions = get_user_permission_slugs(user)
        
        has_any = any(p in user_permissions for p in self.required_permissions)
        if not has_any:
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: requires one of {self.required_permissions}"
            )
        
        return user_permissions


class AllPermissionsRequired:
    def __init__(self, permissions: List[str]):
        self.required_permissions = permissions
    
    def __call__(self, user: Optional[models.User] = Depends(get_current_user)) -> Set[str]:
        if not user:
            raise HTTPException(401, "Authentication required")
        
        user_permissions = get_user_permission_slugs(user)
        
        has_all = all(p in user_permissions for p in self.required_permissions)
        if not has_all:
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: requires all of {self.required_permissions}"
            )
        
        return user_permissions


def check_pipeline_access(
    pipeline_id: str,
    team_id: int,
    user: models.User,
    required_permission: str = "pipeline:read"
) -> bool:
    from plombery.database.repository import get_pipeline_permissions_for_pipeline
    
    permissions = get_pipeline_permissions_for_pipeline(team_id, pipeline_id)
    
    for perm in permissions:
        if perm.user_id == user.id and perm.permission == required_permission:
            return True
        if perm.role_id:
            for user_role in user.roles:
                if user_role.id == perm.role_id and perm.permission == required_permission:
                    return True
    
    user_permissions = get_user_permission_slugs(user)
    if required_permission in user_permissions:
        return True
    
    return False
