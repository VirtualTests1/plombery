from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import selectinload
from sqlalchemy import or_

from plombery.schemas import PipelineRunStatus

from .base import SessionLocal
from .schemas import (
    PipelineRunCreate,
    TeamCreate, TeamUpdate,
    UserCreate, UserUpdate,
    RoleCreate, RoleUpdate,
    VisualPipelineCreate, VisualPipelineUpdate,
    AuditLogCreate,
)
from . import models


def create_pipeline_run(data: PipelineRunCreate):
    with SessionLocal() as db:
        db.expire_on_commit = False

        created_model = models.PipelineRun(**data.model_dump())
        db.add(created_model)
        db.commit()
        db.refresh(created_model)
    return created_model


def update_pipeline_run(
    pipeline_run: models.PipelineRun, end_time: datetime, status: PipelineRunStatus
):
    pipeline_run.duration = (end_time - pipeline_run.start_time).total_seconds() * 1000
    pipeline_run.status = status.value
    with SessionLocal() as db:

        db.query(models.PipelineRun).filter(
            models.PipelineRun.id == pipeline_run.id
        ).update(
            dict(
                duration=pipeline_run.duration,
                status=pipeline_run.status,
                tasks_run=pipeline_run.tasks_run,
            )
        )
        db.commit()


def list_pipeline_runs(
    pipeline_id: Optional[str] = None, 
    trigger_id: Optional[str] = None,
    team_id: Optional[int] = None,
    limit: int = 30
):
    filters = []
    if pipeline_id:
        filters.append(models.PipelineRun.pipeline_id == pipeline_id)
    if trigger_id:
        filters.append(models.PipelineRun.trigger_id == trigger_id)
    if team_id:
        filters.append(models.PipelineRun.team_id == team_id)

    with SessionLocal() as db:
        db.expire_on_commit = False

        pipeline_runs: List[models.PipelineRun] = (
            db.query(models.PipelineRun)
            .filter(*filters)
            .order_by(models.PipelineRun.id.desc())
            .limit(limit)
            .all()
        )

    return pipeline_runs


def get_pipeline_run(pipeline_run_id: int) -> Optional[models.PipelineRun]:
    with SessionLocal() as db:

        pipeline_run: Optional[models.PipelineRun] = db.query(models.PipelineRun).get(
            pipeline_run_id
        )

    return pipeline_run


def get_latest_pipeline_run(pipeline_id, trigger_id):
    with SessionLocal() as db:

        pipeline_run: models.PipelineRun = (
            db.query(models.PipelineRun)
            .filter(
                models.PipelineRun.pipeline_id == pipeline_id,
                models.PipelineRun.trigger_id == trigger_id,
            )
            .order_by(models.PipelineRun.id.desc())
            .first()
        )

    return pipeline_run


def create_team(data: TeamCreate) -> models.Team:
    with SessionLocal() as db:
        db.expire_on_commit = False
        team = models.Team(**data.model_dump())
        db.add(team)
        db.commit()
        db.refresh(team)
    return team


def get_team(team_id: int) -> Optional[models.Team]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        team = db.query(models.Team).get(team_id)
    return team


def get_team_by_slug(slug: str) -> Optional[models.Team]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        team = db.query(models.Team).filter(models.Team.slug == slug).first()
    return team


def list_teams(include_inactive: bool = False) -> List[models.Team]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.Team)
        if not include_inactive:
            query = query.filter(models.Team.is_active == True)
        teams = query.all()
    return teams


def update_team(team_id: int, data: TeamUpdate) -> Optional[models.Team]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        team = db.query(models.Team).get(team_id)
        if not team:
            return None
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(team, key, value)
        
        db.commit()
        db.refresh(team)
    return team


def delete_team(team_id: int) -> bool:
    with SessionLocal() as db:
        team = db.query(models.Team).get(team_id)
        if not team:
            return False
        team.is_active = False
        db.commit()
    return True


def create_user(data: UserCreate, password_hash: Optional[str] = None) -> models.User:
    with SessionLocal() as db:
        db.expire_on_commit = False
        user_data = data.model_dump(exclude={"password"})
        if password_hash:
            user_data["password_hash"] = password_hash
        user = models.User(**user_data)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_user(user_id: int, include_roles: bool = False) -> Optional[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.User)
        if include_roles:
            query = query.options(selectinload(models.User.roles))
        user = query.get(user_id)
    return user


def get_user_by_email(email: str, include_roles: bool = False) -> Optional[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.User).filter(models.User.email == email)
        if include_roles:
            query = query.options(selectinload(models.User.roles).selectinload(models.Role.permissions))
        user = query.first()
    return user


def get_user_by_provider(provider: str, provider_id: str) -> Optional[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        user = db.query(models.User).filter(
            models.User.provider == provider,
            models.User.provider_id == provider_id
        ).first()
    return user


def list_users(team_id: Optional[int] = None, include_inactive: bool = False) -> List[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.User).options(selectinload(models.User.roles))
        
        if team_id:
            query = query.filter(models.User.team_id == team_id)
        if not include_inactive:
            query = query.filter(models.User.is_active == True)
        
        users = query.all()
    return users


def search_users(query: str, team_id: Optional[int] = None) -> List[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        q = db.query(models.User).filter(
            or_(
                models.User.email.ilike(f"%{query}%"),
                models.User.name.ilike(f"%{query}%"),
                models.User.username.ilike(f"%{query}%")
            )
        )
        if team_id:
            q = q.filter(models.User.team_id == team_id)
        users = q.all()
    return users


def update_user(user_id: int, data: UserUpdate) -> Optional[models.User]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        user = db.query(models.User).get(user_id)
        if not user:
            return None
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(user, key, value)
        
        db.commit()
        db.refresh(user)
    return user


def update_user_password(user_id: int, password_hash: str) -> bool:
    with SessionLocal() as db:
        user = db.query(models.User).get(user_id)
        if not user:
            return False
        user.password_hash = password_hash
        db.commit()
    return True


def delete_user(user_id: int) -> bool:
    with SessionLocal() as db:
        user = db.query(models.User).get(user_id)
        if not user:
            return False
        user.is_active = False
        db.commit()
    return True


def get_user_permissions(user_id: int) -> List[models.Permission]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        user = db.query(models.User).options(
            selectinload(models.User.roles).selectinload(models.Role.permissions)
        ).get(user_id)
        
        if not user:
            return []
        
        permissions = set()
        for role in user.roles:
            for permission in role.permissions:
                permissions.add(permission)
        
        return list(permissions)


def create_role(data: RoleCreate) -> models.Role:
    with SessionLocal() as db:
        db.expire_on_commit = False
        role = models.Role(**data.model_dump())
        db.add(role)
        db.commit()
        db.refresh(role)
    return role


def get_role(role_id: int, include_permissions: bool = False) -> Optional[models.Role]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.Role)
        if include_permissions:
            query = query.options(selectinload(models.Role.permissions))
        role = query.get(role_id)
    return role


def get_role_by_slug(slug: str, team_id: Optional[int] = None) -> Optional[models.Role]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.Role).filter(models.Role.slug == slug)
        if team_id:
            query = query.filter(models.Role.team_id == team_id)
        else:
            query = query.filter(models.Role.team_id.is_(None))
        role = query.first()
    return role


def list_roles(team_id: Optional[int] = None) -> List[models.Role]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.Role).options(selectinload(models.Role.permissions))
        if team_id is not None:
            query = query.filter(
                (models.Role.team_id == team_id) | (models.Role.team_id.is_(None) & models.Role.is_system == True)
            )
        roles = query.all()
    return roles


def update_role(role_id: int, data: RoleUpdate) -> Optional[models.Role]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        role = db.query(models.Role).get(role_id)
        if not role:
            return None
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(role, key, value)
        
        db.commit()
        db.refresh(role)
    return role


def delete_role(role_id: int) -> bool:
    with SessionLocal() as db:
        role = db.query(models.Role).get(role_id)
        if not role or role.is_system:
            return False
        db.delete(role)
        db.commit()
    return True


def add_user_to_role(user_id: int, role_id: int) -> bool:
    with SessionLocal() as db:
        existing = db.query(models.UserRole).filter(
            models.UserRole.user_id == user_id,
            models.UserRole.role_id == role_id
        ).first()
        if existing:
            return True
        
        user_role = models.UserRole(user_id=user_id, role_id=role_id)
        db.add(user_role)
        db.commit()
    return True


def remove_user_from_role(user_id: int, role_id: int) -> bool:
    with SessionLocal() as db:
        user_role = db.query(models.UserRole).filter(
            models.UserRole.user_id == user_id,
            models.UserRole.role_id == role_id
        ).first()
        if not user_role:
            return False
        db.delete(user_role)
        db.commit()
    return True


def add_permission_to_role(role_id: int, permission_id: int) -> bool:
    with SessionLocal() as db:
        existing = db.query(models.RolePermission).filter(
            models.RolePermission.role_id == role_id,
            models.RolePermission.permission_id == permission_id
        ).first()
        if existing:
            return True
        
        role_permission = models.RolePermission(role_id=role_id, permission_id=permission_id)
        db.add(role_permission)
        db.commit()
    return True


def remove_permission_from_role(role_id: int, permission_id: int) -> bool:
    with SessionLocal() as db:
        role_permission = db.query(models.RolePermission).filter(
            models.RolePermission.role_id == role_id,
            models.RolePermission.permission_id == permission_id
        ).first()
        if not role_permission:
            return False
        db.delete(role_permission)
        db.commit()
    return True


def create_permission(name: str, slug: str, resource: str, action: str, description: Optional[str] = None) -> models.Permission:
    with SessionLocal() as db:
        db.expire_on_commit = False
        permission = models.Permission(
            name=name,
            slug=slug,
            resource=resource,
            action=action,
            description=description
        )
        db.add(permission)
        db.commit()
        db.refresh(permission)
    return permission


def get_permission(permission_id: int) -> Optional[models.Permission]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        permission = db.query(models.Permission).get(permission_id)
    return permission


def get_permission_by_slug(slug: str) -> Optional[models.Permission]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        permission = db.query(models.Permission).filter(models.Permission.slug == slug).first()
    return permission


def list_permissions() -> List[models.Permission]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        permissions = db.query(models.Permission).all()
    return permissions


def create_visual_pipeline(data: VisualPipelineCreate, team_id: int, created_by: Optional[int] = None) -> models.VisualPipeline:
    with SessionLocal() as db:
        db.expire_on_commit = False
        pipeline_data = data.model_dump()
        pipeline_data["team_id"] = team_id
        pipeline_data["created_by"] = created_by
        pipeline_data["updated_by"] = created_by
        pipeline = models.VisualPipeline(**pipeline_data)
        db.add(pipeline)
        db.commit()
        db.refresh(pipeline)
    return pipeline


def get_visual_pipeline(pipeline_id: int) -> Optional[models.VisualPipeline]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        pipeline = db.query(models.VisualPipeline).get(pipeline_id)
    return pipeline


def get_visual_pipeline_by_pipeline_id(pipeline_id: str, team_id: Optional[int] = None) -> Optional[models.VisualPipeline]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.VisualPipeline).filter(
            models.VisualPipeline.pipeline_id == pipeline_id
        )
        if team_id:
            query = query.filter(models.VisualPipeline.team_id == team_id)
        pipeline = query.first()
    return pipeline


def list_visual_pipelines(team_id: int, include_inactive: bool = False) -> List[models.VisualPipeline]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.VisualPipeline).filter(
            models.VisualPipeline.team_id == team_id
        )
        if not include_inactive:
            query = query.filter(models.VisualPipeline.is_active == True)
        pipelines = query.order_by(models.VisualPipeline.updated_at.desc()).all()
    return pipelines


def update_visual_pipeline(pipeline_id: int, data: VisualPipelineUpdate, updated_by: Optional[int] = None) -> Optional[models.VisualPipeline]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        pipeline = db.query(models.VisualPipeline).get(pipeline_id)
        if not pipeline:
            return None
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(pipeline, key, value)
        
        pipeline.version += 1
        if updated_by:
            pipeline.updated_by = updated_by
        
        db.commit()
        db.refresh(pipeline)
    return pipeline


def delete_visual_pipeline(pipeline_id: int) -> bool:
    with SessionLocal() as db:
        pipeline = db.query(models.VisualPipeline).get(pipeline_id)
        if not pipeline:
            return False
        db.delete(pipeline)
        db.commit()
    return True


def create_audit_log(data: AuditLogCreate, team_id: Optional[int] = None, user_id: Optional[int] = None, ip_address: Optional[str] = None, user_agent: Optional[str] = None) -> models.AuditLog:
    with SessionLocal() as db:
        db.expire_on_commit = False
        log_data = data.model_dump()
        log_data["team_id"] = team_id
        log_data["user_id"] = user_id
        log_data["ip_address"] = ip_address
        log_data["user_agent"] = user_agent
        audit_log = models.AuditLog(**log_data)
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
    return audit_log


def list_audit_logs(
    team_id: Optional[int] = None,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    resource: Optional[str] = None,
    limit: int = 100
) -> List[models.AuditLog]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        query = db.query(models.AuditLog).options(selectinload(models.AuditLog.user))
        
        filters = []
        if team_id:
            filters.append(models.AuditLog.team_id == team_id)
        if user_id:
            filters.append(models.AuditLog.user_id == user_id)
        if action:
            filters.append(models.AuditLog.action == action)
        if resource:
            filters.append(models.AuditLog.resource == resource)
        
        if filters:
            query = query.filter(*filters)
        
        logs = query.order_by(models.AuditLog.created_at.desc()).limit(limit).all()
    return logs


def get_audit_log(log_id: int) -> Optional[models.AuditLog]:
    with SessionLocal() as db:
        db.expire_on_commit = False
        log = db.query(models.AuditLog).options(selectinload(models.AuditLog.user)).get(log_id)
    return log
