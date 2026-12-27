"""Authentication: local (JWT cookie) + generic OIDC (mixed mode, JIT provisioning)."""
from __future__ import annotations

import logging
import time
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core import admin_notice, login_throttle, password_reset
from app.core.config import get_settings, effective_value
from app.core.security import (
    cookie_props,
    create_access_token,
    hash_password,
    verify_password,
)
from app.core.settings_service import get_resolved_settings
from app.db.session import get_session
from app.models.core import AuthProvider, PushSubscription, User, UserRole
from app.models.gift_exchange import GiftGroup, Person
from app.models.wishlist import WishlistShare
from app.schemas import (
    AdminUserOut,
    ChangePasswordRequest,
    CreateUserRequest,
    LoginRequest,
    NewUsersOut,
    NewUsersSeenRequest,
    OIDCLoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
    UpdateSelfRequest,
    UpdateUserRequest,
    UserOut,
)

logger = logging.getLogger("wishdeck.auth")
router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(**cookie_props(), value=token)


MIN_PASSWORD_LENGTH = 8


def _normalize_email(email: str) -> str:
    """Emails are compared and stored without regard to case or outer spaces."""
    email = email.strip().lower()
    if "@" not in email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid email"
        )
    return email


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters",
        )


def _set_password(user: User, password: str) -> None:
    """Change the password of an existing account, and end its logins everywhere."""
    _check_password(password)
    user.hashed_password = hash_password(password)
    user.logins_valid_from = int(time.time())


def _keep_logged_in(response: Response, user: User) -> None:
    """Replace the login in this browser after a password change."""
    _set_auth_cookie(response, create_access_token(user.id, {"role": user.role.value}))


async def _check_may_register(session: AsyncSession, email: str) -> None:
    """Rules for creating an account with a password. SSO has OIDC_AUTO_CREATE_USERS."""
    if not await effective_value("ENABLE_REGISTRATION", session):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Registration disabled")
    domains = {
        d.strip().lower().removeprefix("@")
        for d in (await effective_value("ALLOWED_EMAIL_DOMAINS", session) or "").split(",")
        if d.strip()
    }
    if domains and email.rsplit("@", 1)[-1].strip().lower() not in domains:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Email domain not allowed"
        )


async def _find_by_email(session: AsyncSession, email: str) -> User | None:
    """Find a user by email, ignoring case.

    Accounts created before emails were normalized may differ only by case, so
    an exact match wins.
    """
    email = email.strip()
    rows = (await session.execute(
        select(User).where(func.lower(User.email) == email.lower()).order_by(User.created_at)
    )).scalars().all()
    return next((u for u in rows if u.email == email), rows[0] if rows else None)


async def _choose_username(session: AsyncSession, requested: str | None, email: str) -> str:
    """Use the requested username if it is free, or derive a free one from the email."""
    if not requested:
        return await _unique_username(session, email.split("@")[0])
    taken = (
        await session.execute(select(User).where(User.username == requested))
    ).scalar_one_or_none()
    if taken:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username already in use"
        )
    return requested


async def _unique_username(session: AsyncSession, base: str) -> str:
    """Return a username based on ``base`` that does not already exist."""
    candidate = base
    counter = 1
    while True:
        exists = (
            await session.execute(select(User).where(User.username == candidate))
        ).scalar_one_or_none()
        if not exists:
            return candidate
        counter += 1
        candidate = f"{base}{counter}"


async def _notify_admins(
    session: AsyncSession, background_tasks: BackgroundTasks, user: User
) -> None:
    """Tell the admins that ``user`` signed up, without delaying the sign-up."""
    user.is_new = True
    recipients = await admin_notice.prepare(session)
    notice = admin_notice.registration_notice(recipients, user.full_name, user.email)
    # The request's own commit waits for background tasks. Save the account now, or
    # its owner can't log in until the messages are sent.
    await session.commit()
    background_tasks.add_task(admin_notice.deliver, recipients, notice)


# --------------------------------------------------------------------------
# Local auth
# --------------------------------------------------------------------------
@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> User:
    await _check_may_register(session, payload.email)
    email = _normalize_email(payload.email)
    _check_password(payload.password)
    if await _find_by_email(session, email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=email,
        username=await _choose_username(session, payload.username, email),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.ADMIN if not (await session.execute(select(User))).scalars().first() else UserRole.USER,
    )
    session.add(user)
    if user.role != UserRole.ADMIN:  # the first account is the admin's own
        await _notify_admins(session, background_tasks, user)
    await session.flush()
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    attempt_key = payload.username.strip().lower()
    if login_throttle.is_blocked(attempt_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed logins"
        )
    user = await _find_by_email(session, payload.username)
    if not user or user.auth_provider != AuthProvider.LOCAL or not verify_password(
        payload.password, user.hashed_password
    ):
        login_throttle.record_failure(attempt_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    login_throttle.clear(attempt_key)
    token = create_access_token(user.id, {"role": user.role.value})
    _set_auth_cookie(response, token)
    return TokenResponse(access_token=token)


@router.post("/logout")
async def logout(response: Response) -> Response:
    response.delete_cookie("access_token", path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.put("/me", response_model=UserOut)
async def update_me(
    payload: UpdateSelfRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> User:
    """Let the logged-in user edit their own display name."""
    if payload.full_name is not None:
        user.full_name = payload.full_name or None
    await session.flush()
    return user


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_own_password(
    payload: ChangePasswordRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> None:
    """Change one's own password. Not available to accounts that sign in with SSO.

    Other devices are logged out; the one in use stays logged in.
    """
    if user.auth_provider != AuthProvider.LOCAL:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="This account signs in with SSO"
        )
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Current password is incorrect"
        )
    _set_password(user, payload.new_password)
    await session.flush()
    _keep_logged_in(response, user)


@router.post("/password-reset/request", status_code=status.HTTP_204_NO_CONTENT)
async def request_password_reset(
    payload: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> None:
    """Email a link for choosing a new password. The answer never tells who has an account."""
    app_settings = {s["key"]: s["value"] for s in await get_resolved_settings(session)}
    if not password_reset.is_available(app_settings):
        return
    user = await _find_by_email(session, payload.email)
    if not user or not user.is_active or user.auth_provider != AuthProvider.LOCAL:
        return
    if password_reset.may_send(user.id):
        background_tasks.add_task(
            password_reset.send_link, app_settings, user.email, password_reset.create_token(user)
        )


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    session: AsyncSession = Depends(get_session),
) -> None:
    user_id = password_reset.claimed_user_id(payload.token)
    user = await session.get(User, user_id) if user_id else None
    if (
        not user
        or not user.is_active
        or user.auth_provider != AuthProvider.LOCAL
        or not password_reset.is_valid(payload.token, user)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset link"
        )
    _set_password(user, payload.new_password)
    await session.flush()
    login_throttle.clear(user.email.lower())


# --------------------------------------------------------------------------
# OIDC (generic OpenID Connect, mixed mode)
# --------------------------------------------------------------------------
@router.get("/oidc/config")
async def oidc_config(session: AsyncSession = Depends(get_session)) -> dict:
    enabled = await effective_value("OIDC_ENABLED", session)
    return {
        "enabled": bool(enabled),
        "name": await effective_value("OIDC_NAME", session),
        "issuer_url": await effective_value("OIDC_ISSUER_URL", session),
        "client_id": await effective_value("OIDC_CLIENT_ID", session),
        "scopes": await effective_value("OIDC_SCOPES", session) or "openid email profile",
    }


@router.post("/oidc/callback", response_model=TokenResponse)
async def oidc_callback(
    payload: OIDCLoginRequest,
    response: Response,
    request: Request,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """Exchange the OIDC authorization code for user info and issue a local JWT.

    Uses httpx2 against the issuer's discovery metadata.
    """
    if not await effective_value("OIDC_ENABLED", session):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="OIDC disabled")

    import httpx2

    issuer = await effective_value("OIDC_ISSUER_URL", session)
    client_id = await effective_value("OIDC_CLIENT_ID", session)
    client_secret = await effective_value("OIDC_CLIENT_SECRET", session)
    scopes = (await effective_value("OIDC_SCOPES", session)) or "openid email profile"
    redirect_uri = payload.redirect_uri or settings.OIDC_REDIRECT_URI \
        or f"{settings.BASE_URL}/oidc/callback"

    discovery_url = f"{issuer.rstrip('/')}/.well-known/openid-configuration"
    try:
        async with httpx2.AsyncClient() as http_client:
            metadata = (await http_client.get(discovery_url)).json()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OIDC discovery failed: {exc}",
        ) from exc

    try:
        async with httpx2.AsyncClient() as http_client:
            token_resp = await http_client.post(
                metadata["token_endpoint"],
                data={
                    "grant_type": "authorization_code",
                    "code": payload.code,
                    "redirect_uri": redirect_uri,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "scope": scopes,
                },
            )
            if token_resp.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"OIDC token exchange failed: {token_resp.status_code} {token_resp.text}",
                )
            token = token_resp.json()
    except httpx2.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OIDC token exchange failed: {exc}",
        ) from exc

    access_token = token.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OIDC provider returned no access_token",
        )

    try:
        async with httpx2.AsyncClient() as http_client:
            userinfo_resp = await http_client.get(
                metadata["userinfo_endpoint"],
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if userinfo_resp.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"OIDC userinfo failed: {userinfo_resp.status_code} {userinfo_resp.text}",
                )
            userinfo = userinfo_resp.json()
    except httpx2.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OIDC userinfo failed: {exc}",
        ) from exc

    subject = str(userinfo.get("sub") or "")
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="OIDC provider returned no user id"
        )
    email = userinfo.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="OIDC provider returned no email"
        )

    user = (await session.execute(
        select(User).where(User.oidc_subject == subject)
    )).scalar_one_or_none()

    if user is None:  # JIT provisioning on first login
        existing = await _find_by_email(session, email)
        if existing:
            # Without this, anyone could take over an account by typing its email at
            # the provider. Providers that say nothing about it are trusted.
            if str(userinfo.get("email_verified", True)).lower() == "false":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Email not verified by the provider",
                )
            existing.oidc_subject = subject
            existing.auth_provider = AuthProvider.OIDC
            user = existing
        else:
            if not await effective_value("OIDC_AUTO_CREATE_USERS", session):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN, detail="Registration disabled"
                )
            email = _normalize_email(email)
            role = await effective_value("OIDC_DEFAULT_ROLE", session)
            base_username = email.split("@")[0]
            username = await _unique_username(session, base_username)
            user = User(
                email=email,
                username=username,
                full_name=userinfo.get("name"),
                avatar_url=userinfo.get("picture"),
                auth_provider=AuthProvider.OIDC,
                oidc_subject=subject,
                role=UserRole.ADMIN if role == "admin" else UserRole.USER,
            )
            session.add(user)
            await _notify_admins(session, background_tasks, user)
        await session.flush()

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    jwt_token = create_access_token(user.id, {"role": user.role.value})
    _set_auth_cookie(response, jwt_token)
    return TokenResponse(access_token=jwt_token)


# --------------------------------------------------------------------------
# Admin: user management
# --------------------------------------------------------------------------
@router.get("/users", response_model=list[AdminUserOut])
async def list_users(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> list[User]:
    rows = (await session.execute(select(User).order_by(User.created_at.desc()))).scalars().all()
    return rows


@router.get("/users/new", response_model=NewUsersOut)
async def count_new_users(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> NewUsersOut:
    """How many people signed up since an admin last looked at the user list."""
    count = await session.scalar(select(func.count()).where(User.is_new.is_(True)))
    return NewUsersOut(count=count or 0)


@router.post("/users/seen", status_code=status.HTTP_204_NO_CONTENT)
async def mark_new_users_seen(
    payload: NewUsersSeenRequest,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> Response:
    await session.execute(
        update(User).where(User.id.in_(payload.user_ids)).values(is_new=False)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: CreateUserRequest,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> User:
    email = _normalize_email(payload.email)
    _check_password(payload.password)
    if await _find_by_email(session, email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    role = UserRole.ADMIN if payload.role == "admin" else UserRole.USER
    user = User(
        email=email,
        username=await _choose_username(session, payload.username, email),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        auth_provider=AuthProvider.LOCAL,
        role=role,
    )
    session.add(user)
    await session.flush()
    return user


@router.put("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
) -> User:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Profile fields. Empty strings from the UI are normalized to None so a
    # cleared username/name is persisted as NULL rather than an empty string.
    if payload.email is not None and payload.email != user.email:
        email = _normalize_email(payload.email)
        conflict = await _find_by_email(session, email)
        if conflict and conflict.id != user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Email already in use"
            )
        user.email = email
    if payload.username is not None:
        username = payload.username or None
        if username != user.username:
            conflict = (
                await session.execute(select(User).where(User.username == username))
            ).scalar_one_or_none()
            if conflict and conflict.id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT, detail="Username already in use"
                )
            user.username = username
    if payload.full_name is not None:
        user.full_name = payload.full_name or None

    if payload.role is not None:
        # Prevent an admin from demoting themselves and getting locked out.
        if user.id == admin.id and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own admin role",
            )
        user.role = UserRole.ADMIN if payload.role == "admin" else UserRole.USER
    if payload.is_active is not None:
        if user.id == admin.id and not payload.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account",
            )
        user.is_active = payload.is_active
    if payload.password:
        _set_password(user, payload.password)
        if user.id == admin.id:
            _keep_logged_in(response, user)
    await session.flush()
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
) -> Response:
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    # The gift groups and people they organized are shared with others, so the admin
    # takes them over. SQLite does not enforce foreign keys here, so also clean up
    # what refers to the account.
    await session.execute(
        update(GiftGroup).where(GiftGroup.owner_id == user_id).values(owner_id=admin.id)
    )
    await session.execute(
        update(Person).where(Person.created_by == user_id).values(created_by=admin.id)
    )
    await session.execute(
        update(Person).where(Person.user_id == user_id).values(user_id=None)
    )
    await session.execute(delete(PushSubscription).where(PushSubscription.user_id == user_id))
    await session.execute(delete(WishlistShare).where(WishlistShare.user_id == user_id))
    await session.delete(user)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


__all__ = ["router"]
