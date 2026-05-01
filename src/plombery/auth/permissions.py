from typing import Any, List, Optional, Set
from enum import Enum
from dataclasses import dataclass


class Resource(str, Enum):
    TEAM = "team"
    USER = "user"
    ROLE = "role"
    PERMISSION = "permission"
    PIPELINE = "pipeline"
    VISUAL_PIPELINE = "visual_pipeline"
    RUN = "run"
    TRIGGER = "trigger"
    AUDIT_LOG = "audit_log"


class Action(str, Enum):
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    RUN = "run"
    MANAGE = "manage"


@dataclass
class PermissionDef:
    slug: str
    name: str
    resource: Resource
    action: Action
    description: str = ""


DEFAULT_PERMISSIONS: List[PermissionDef] = [
    PermissionDef(
        slug="team:read",
        name="Read Team",
        resource=Resource.TEAM,
        action=Action.READ,
        description="View team information"
    ),
    PermissionDef(
        slug="team:update",
        name="Update Team",
        resource=Resource.TEAM,
        action=Action.UPDATE,
        description="Update team settings"
    ),
    PermissionDef(
        slug="team:delete",
        name="Delete Team",
        resource=Resource.TEAM,
        action=Action.DELETE,
        description="Delete the team"
    ),
    PermissionDef(
        slug="user:read",
        name="Read Users",
        resource=Resource.USER,
        action=Action.READ,
        description="View team users"
    ),
    PermissionDef(
        slug="user:create",
        name="Create Users",
        resource=Resource.USER,
        action=Action.CREATE,
        description="Invite/create new users"
    ),
    PermissionDef(
        slug="user:update",
        name="Update Users",
        resource=Resource.USER,
        action=Action.UPDATE,
        description="Update user information"
    ),
    PermissionDef(
        slug="user:delete",
        name="Delete Users",
        resource=Resource.USER,
        action=Action.DELETE,
        description="Remove users from team"
    ),
    PermissionDef(
        slug="role:read",
        name="Read Roles",
        resource=Resource.ROLE,
        action=Action.READ,
        description="View roles and permissions"
    ),
    PermissionDef(
        slug="role:create",
        name="Create Roles",
        resource=Resource.ROLE,
        action=Action.CREATE,
        description="Create new roles"
    ),
    PermissionDef(
        slug="role:update",
        name="Update Roles",
        resource=Resource.ROLE,
        action=Action.UPDATE,
        description="Update roles and their permissions"
    ),
    PermissionDef(
        slug="role:delete",
        name="Delete Roles",
        resource=Resource.ROLE,
        action=Action.DELETE,
        description="Delete custom roles"
    ),
    PermissionDef(
        slug="pipeline:read",
        name="Read Pipelines",
        resource=Resource.PIPELINE,
        action=Action.READ,
        description="View pipeline definitions"
    ),
    PermissionDef(
        slug="pipeline:create",
        name="Create Pipelines",
        resource=Resource.PIPELINE,
        action=Action.CREATE,
        description="Create new pipelines"
    ),
    PermissionDef(
        slug="pipeline:update",
        name="Update Pipelines",
        resource=Resource.PIPELINE,
        action=Action.UPDATE,
        description="Edit existing pipelines"
    ),
    PermissionDef(
        slug="pipeline:delete",
        name="Delete Pipelines",
        resource=Resource.PIPELINE,
        action=Action.DELETE,
        description="Delete pipelines"
    ),
    PermissionDef(
        slug="pipeline:run",
        name="Run Pipelines",
        resource=Resource.PIPELINE,
        action=Action.RUN,
        description="Trigger pipeline execution"
    ),
    PermissionDef(
        slug="visual_pipeline:read",
        name="Read Visual Pipelines",
        resource=Resource.VISUAL_PIPELINE,
        action=Action.READ,
        description="View visual pipeline definitions"
    ),
    PermissionDef(
        slug="visual_pipeline:create",
        name="Create Visual Pipelines",
        resource=Resource.VISUAL_PIPELINE,
        action=Action.CREATE,
        description="Create new visual pipelines"
    ),
    PermissionDef(
        slug="visual_pipeline:update",
        name="Update Visual Pipelines",
        resource=Resource.VISUAL_PIPELINE,
        action=Action.UPDATE,
        description="Edit existing visual pipelines"
    ),
    PermissionDef(
        slug="visual_pipeline:delete",
        name="Delete Visual Pipelines",
        resource=Resource.VISUAL_PIPELINE,
        action=Action.DELETE,
        description="Delete visual pipelines"
    ),
    PermissionDef(
        slug="run:read",
        name="Read Runs",
        resource=Resource.RUN,
        action=Action.READ,
        description="View pipeline runs and logs"
    ),
    PermissionDef(
        slug="trigger:read",
        name="Read Triggers",
        resource=Resource.TRIGGER,
        action=Action.READ,
        description="View trigger configurations"
    ),
    PermissionDef(
        slug="trigger:update",
        name="Update Triggers",
        resource=Resource.TRIGGER,
        action=Action.UPDATE,
        description="Enable/disable triggers"
    ),
    PermissionDef(
        slug="audit_log:read",
        name="Read Audit Logs",
        resource=Resource.AUDIT_LOG,
        action=Action.READ,
        description="View audit logs"
    ),
]


SYSTEM_ROLES: List[dict] = [
    {
        "slug": "owner",
        "name": "Owner",
        "description": "Full access to all team resources",
        "is_system": True,
        "permissions": [p.slug for p in DEFAULT_PERMISSIONS]
    },
    {
        "slug": "admin",
        "name": "Admin",
        "description": "Manage users, roles, and pipelines",
        "is_system": True,
        "permissions": [
            "team:read", "team:update",
            "user:read", "user:create", "user:update", "user:delete",
            "role:read", "role:create", "role:update", "role:delete",
            "pipeline:read", "pipeline:create", "pipeline:update", "pipeline:delete", "pipeline:run",
            "visual_pipeline:read", "visual_pipeline:create", "visual_pipeline:update", "visual_pipeline:delete",
            "run:read",
            "trigger:read", "trigger:update",
            "audit_log:read"
        ]
    },
    {
        "slug": "editor",
        "name": "Editor",
        "description": "Create and edit pipelines",
        "is_system": True,
        "permissions": [
            "team:read",
            "user:read",
            "role:read",
            "pipeline:read", "pipeline:create", "pipeline:update", "pipeline:run",
            "visual_pipeline:read", "visual_pipeline:create", "visual_pipeline:update",
            "run:read",
            "trigger:read", "trigger:update"
        ]
    },
    {
        "slug": "viewer",
        "name": "Viewer",
        "description": "View pipelines and runs",
        "is_system": True,
        "permissions": [
            "team:read",
            "pipeline:read",
            "visual_pipeline:read",
            "run:read",
            "trigger:read"
        ]
    }
]


class PermissionChecker:
    def __init__(self, user_permissions: Set[str]):
        self.user_permissions = user_permissions
    
    def has_permission(self, resource: Resource, action: Action) -> bool:
        slug = f"{resource.value}:{action.value}"
        return slug in self.user_permissions
    
    def has_any_permission(self, slugs: List[str]) -> bool:
        return any(slug in self.user_permissions for slug in slugs)
    
    def has_all_permissions(self, slugs: List[str]) -> bool:
        return all(slug in self.user_permissions for slug in slugs)


def build_permission_slug(resource: str, action: str) -> str:
    return f"{resource}:{action}"
