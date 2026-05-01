from typing import Optional, Set
from datetime import datetime
from authlib.integrations.starlette_client import OAuth, StarletteOAuth2App
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Header
from fastapi.responses import RedirectResponse
from httpx import HTTPStatusError
from pydantic import BaseModel, HttpUrl, EmailStr
from starlette.middleware.sessions import SessionMiddleware

from plombery.auth.providers import get_provider_config
from plombery.auth.security import (
    verify_password, get_password_hash,
    create_tokens_for_user, decode_token,
    TokenData
)
from plombery.config import settings
from plombery.database import models
from plombery.database.schemas import (
    UserLogin, UserRegister, User as UserSchema,
    TeamCreate, RoleCreate
)
from plombery.database.repository import (
    get_user_by_email, get_user_by_provider, create_user, update_user,
    get_user_permissions, get_team, create_team,
    get_role_by_slug, create_role, add_user_to_role,
    list_permissions, get_permission_by_slug, create_permission,
    add_permission_to_role
)
from plombery.auth.permissions import DEFAULT_PERMISSIONS, SYSTEM_ROLES


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSchema


class RefreshTokenRequest(BaseModel):
    refresh_token: str


def build_auth_router(app: FastAPI) -> APIRouter:
    router = APIRouter(
        prefix="/auth",
        tags=["Authentication"],
    )

    if not settings.auth:
        @router.get("/whoami")
        async def get_current_user_no_auth(request: Request):
            return {
                "user": None,
                "is_authentication_enabled": False,
            }

        @router.post("/local-login")
        async def local_login_no_auth(credentials: UserLogin):
            raise HTTPException(400, "Authentication is not enabled")

        @router.post("/register")
        async def register_no_auth(user_data: UserRegister):
            raise HTTPException(400, "Authentication is not enabled")

        return router

    app.add_middleware(
        SessionMiddleware, secret_key=settings.auth.secret_key.get_secret_value()
    )

    _initialize_permissions_and_roles()

    if settings.auth.provider:
        provider_config = get_provider_config(settings.auth.provider)

        if not provider_config:
            raise ValueError(
                f"Unsupported authentication provider: {settings.auth.provider}"
            )

        settings.auth.server_metadata_url = HttpUrl(provider_config.get("metadata_url"))
        settings.auth.client_kwargs = provider_config.get("client_kwargs")

    server_metadata_url = (
        str(settings.auth.server_metadata_url)
        if settings.auth.server_metadata_url
        else None
    )
    access_token_url = (
        str(settings.auth.access_token_url) if settings.auth.access_token_url else None
    )
    authorize_url = (
        str(settings.auth.authorize_url) if settings.auth.authorize_url else None
    )
    jwks_uri = str(settings.auth.jwks_uri) if settings.auth.jwks_uri else None

    oauth = OAuth()
    oauth.register(
        name="default",
        client_id=settings.auth.client_id.get_secret_value(),
        client_secret=settings.auth.client_secret.get_secret_value(),
        server_metadata_url=server_metadata_url,
        access_token_url=access_token_url,
        authorize_url=authorize_url,
        jwks_uri=jwks_uri,
        client_kwargs=settings.auth.client_kwargs,
    )

    if not oauth.default:
        raise ValueError("Error registering OAuth client")

    oauth_client: StarletteOAuth2App = oauth.default

    @router.get("/login")
    async def login(request: Request):
        redirect_uri = request.url_for("auth_redirect")

        try:
            return await oauth_client.authorize_redirect(request, redirect_uri)
        except HTTPStatusError as e:
            print(f"Unable to authenticate. Error: {e}")
            raise HTTPException(401, "Unable to authenticate") from e

    @router.post("/logout")
    async def logout(request: Request):
        request.session.pop("user", None)

    @router.post("/local-login", response_model=TokenResponse)
    async def local_login(credentials: UserLogin, request: Request):
        user = get_user_by_email(credentials.email, include_roles=True)
        
        if not user:
            raise HTTPException(401, "Invalid email or password")
        
        if not user.is_active:
            raise HTTPException(403, "User account is disabled")
        
        if user.provider == "local":
            if not user.password_hash:
                raise HTTPException(401, "Invalid email or password")
            if not verify_password(credentials.password, user.password_hash):
                raise HTTPException(401, "Invalid email or password")
        
        user.last_login_at = datetime.utcnow()
        update_user(user.id, UserSchema.model_validate(user).model_dump(exclude_unset=True))
        
        access_token, refresh_token = create_tokens_for_user(
            user_id=user.id,
            team_id=user.team_id,
            email=user.email
        )
        
        user_schema = UserSchema.model_validate(user)
        permissions = get_user_permissions(user.id)
        user_schema.roles = [role for role in user.roles] if user.roles else []
        
        request.session["user"] = {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "team_id": user.team_id
        }
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=user_schema
        )

    @router.post("/register", response_model=TokenResponse)
    async def register(user_data: UserRegister, request: Request):
        existing_user = get_user_by_email(user_data.email)
        if existing_user:
            raise HTTPException(400, "Email already registered")
        
        team_slug = user_data.email.split("@")[0].lower().replace(".", "-")
        team = create_team(TeamCreate(
            name=f"{user_data.name or user_data.email}'s Team",
            slug=team_slug,
            description="Auto-created team"
        ))
        
        password_hash = get_password_hash(user_data.password)
        user = create_user(
            UserCreate(
                email=user_data.email,
                name=user_data.name,
                username=user_data.username,
                team_id=team.id
            ),
            password_hash=password_hash
        )
        
        viewer_role = get_role_by_slug("viewer")
        if viewer_role:
            add_user_to_role(user.id, viewer_role.id)
        
        user.last_login_at = datetime.utcnow()
        update_user(user.id, UserSchema.model_validate(user).model_dump(exclude_unset=True))
        
        access_token, refresh_token = create_tokens_for_user(
            user_id=user.id,
            team_id=user.team_id,
            email=user.email
        )
        
        request.session["user"] = {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "team_id": user.team_id
        }
        
        user_schema = UserSchema.model_validate(user)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=user_schema
        )

    @router.post("/refresh", response_model=TokenResponse)
    async def refresh_token(refresh_request: RefreshTokenRequest):
        payload = decode_token(refresh_request.refresh_token)
        if not payload:
            raise HTTPException(401, "Invalid or expired refresh token")
        
        if payload.get("type") != "refresh":
            raise HTTPException(401, "Invalid token type")
        
        user_id = int(payload.get("sub"))
        team_id = payload.get("team_id")
        email = payload.get("email")
        
        user = get_user_by_email(email, include_roles=True)
        if not user or user.id != user_id:
            raise HTTPException(401, "User not found")
        
        if not user.is_active:
            raise HTTPException(403, "User account is disabled")
        
        access_token, new_refresh_token = create_tokens_for_user(
            user_id=user.id,
            team_id=user.team_id,
            email=user.email
        )
        
        user_schema = UserSchema.model_validate(user)
        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            user=user_schema
        )

    @router.get("/whoami")
    async def get_current_user(request: Request, authorization: Optional[str] = Header(None)):
        user = request.session.get("user")
        
        if not user and authorization:
            if authorization.startswith("Bearer "):
                token = authorization[7:]
                payload = decode_token(token)
                if payload and payload.get("type") == "access":
                    user = {
                        "id": int(payload.get("sub")),
                        "email": payload.get("email"),
                        "team_id": payload.get("team_id")
                    }
        
        user_data = None
        if user:
            db_user = get_user_by_email(user.get("email"), include_roles=True)
            if db_user:
                user_data = UserSchema.model_validate(db_user).model_dump()
        
        return {
            "user": user_data,
            "is_authentication_enabled": True,
        }

    @router.get("/providers")
    async def get_providers():
        if not settings.auth:
            return []

        return [
            {
                "id": settings.auth.provider,
                "name": provider_config.get("name"),
                "redirect_url": "/api/auth/redirect",
            }
        ]

    @router.get("/redirect")
    async def auth_redirect(request: Request):
        try:
            token: dict = await oauth_client.authorize_access_token(request)
        except Exception as e:
            print(f"Unable to authenticate. Error: {e}")
            raise HTTPException(401, "Unable to authenticate") from e

        user_info = token.get("userinfo")

        if not user_info:
            raise HTTPException(401, "Unable to authenticate. Error: No user info")

        provider = settings.auth.provider or "oauth"
        provider_id = user_info.get("sub")
        
        user = get_user_by_provider(provider, provider_id)
        
        if not user:
            email = user_info.get("email")
            if email:
                user = get_user_by_email(email)
            
            if not user:
                team_slug = email.split("@")[0].lower().replace(".", "-") if email else f"user-{provider_id}"
                team = create_team(TeamCreate(
                    name=f"{user_info.get('name', email)}'s Team",
                    slug=team_slug,
                    description="Auto-created team from OAuth"
                ))
                
                user = create_user(
                    UserCreate(
                        email=email or f"{provider_id}@{provider}.local",
                        name=user_info.get("name"),
                        team_id=team.id
                    )
                )
                
                user.provider = provider
                user.provider_id = provider_id
                user.is_verified = True
                
                viewer_role = get_role_by_slug("viewer")
                if viewer_role:
                    add_user_to_role(user.id, viewer_role.id)
                
                update_user(user.id, UserSchema.model_validate(user).model_dump(exclude_unset=True))
        
        user.last_login_at = datetime.utcnow()
        update_user(user.id, UserSchema.model_validate(user).model_dump(exclude_unset=True))
        
        request.session["user"] = {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "team_id": user.team_id
        }

        return RedirectResponse(url=str(settings.frontend_url))

    return router


def _initialize_permissions_and_roles():
    existing_permissions = list_permissions()
    existing_slugs = {p.slug for p in existing_permissions}
    
    for perm_def in DEFAULT_PERMISSIONS:
        if perm_def.slug not in existing_slugs:
            create_permission(
                name=perm_def.name,
                slug=perm_def.slug,
                resource=perm_def.resource.value,
                action=perm_def.action.value,
                description=perm_def.description
            )
    
    for role_def in SYSTEM_ROLES:
        existing_role = get_role_by_slug(role_def["slug"])
        if not existing_role:
            role = create_role(RoleCreate(
                name=role_def["name"],
                slug=role_def["slug"],
                description=role_def["description"]
            ))
            role.is_system = True
            
            for perm_slug in role_def["permissions"]:
                perm = get_permission_by_slug(perm_slug)
                if perm:
                    add_permission_to_role(role.id, perm.id)


async def _needs_auth(request: Request):
    if not settings.auth:
        return None

    user = request.session.get("user")
    
    if not user:
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            payload = decode_token(token)
            if payload and payload.get("type") == "access":
                user = {
                    "id": int(payload.get("sub")),
                    "email": payload.get("email"),
                    "team_id": payload.get("team_id")
                }

    if not user:
        raise HTTPException(401, "You must be authenticated to access this API route")

    db_user = get_user_by_email(user.get("email"), include_roles=True)
    if not db_user:
        raise HTTPException(401, "User not found")
    
    if not db_user.is_active:
        raise HTTPException(403, "User account is disabled")
    
    return db_user


async def get_current_user(request: Request) -> Optional[models.User]:
    try:
        return await _needs_auth(request)
    except HTTPException:
        return None


def get_user_team_id(user: models.User) -> Optional[int]:
    return user.team_id if user else None


def get_user_permission_slugs(user: models.User) -> Set[str]:
    if not user:
        return set()
    
    permissions = get_user_permissions(user.id)
    return {p.slug for p in permissions}


NeedsAuth = Depends(_needs_auth)
