from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.api.deps import (
    get_current_active_user,
    get_current_superuser,
    get_db,
    authenticate_user,
    create_tokens,
    store_refresh_token,
    revoke_refresh_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User, Workspace, WorkspaceMember, RefreshToken
from app.schemas.auth import (
    Token,
    LoginRequest,
    RegisterRequest,
    RefreshTokenRequest,
    UserResponse,
    WorkspaceCreate,
    WorkspaceUpdate,
    WorkspaceResponse,
    WorkspaceListResponse,
    WorkspaceMemberCreate,
    WorkspaceMemberUpdate,
    WorkspaceMemberResponse,
    WorkspaceMemberListResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    ChangePasswordRequest,
)
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, decode_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register(user_data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user."""
    # Check if user exists
    result = await db.execute(select(User).where(User.email == user_data.email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )

    # Create user
    user = User(
        email=user_data.email,
        full_name=user_data.full_name,
        hashed_password=get_password_hash(user_data.password),
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Create default workspace
    workspace = Workspace(
        name=f"{user_data.full_name or user_data.email}'s Workspace",
        slug=user_data.email.split("@")[0].lower().replace(".", "-") + "-workspace",
        owner_id=user.id,
    )
    db.add(workspace)
    await db.flush()

    # Add user as owner
    member = WorkspaceMember(
        user_id=user.id,
        workspace_id=workspace.id,
        role=WorkspaceMember.Role.OWNER,
    )
    db.add(member)
    await db.commit()
    await db.refresh(user)

    return user


@router.post("/login", response_model=Token)
async def login(
    response: Response, login_data: LoginRequest, db: AsyncSession = Depends(get_db)
):
    """Login user and return tokens."""
    user = await authenticate_user(db, login_data.email, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Update last login
    user.last_login_at = datetime.utcnow()
    await db.commit()

    # Create tokens
    tokens = await create_tokens(user)

    # Store refresh token
    if login_data.remember_me:
        refresh_expires = datetime.utcnow() + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS * 2
        )
    else:
        refresh_expires = datetime.utcnow() + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

    await store_refresh_token(
        db,
        user.id,
        tokens["refresh_token"],
        refresh_expires,
        user_agent="API Login",
        ip_address="127.0.0.1",
    )

    # Set refresh token as HttpOnly cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens["refresh_token"],
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    return {
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/refresh", response_model=Token)
async def refresh_token(
    response: Response,
    request: Request,
    refresh_data: Optional[RefreshTokenRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """Refresh access token using refresh token."""
    # Get refresh token from body or cookie
    refresh_token = (
        refresh_data.refresh_token
        if refresh_data
        else request.cookies.get("refresh_token")
    )

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not provided",
        )

    # Verify token
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )

    # Check if token exists and not revoked
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token == refresh_token)
    )
    stored_token = result.scalar_one_or_none()

    if not stored_token or stored_token.is_revoked() or stored_token.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired or revoked",
        )

    # Get user
    user_id = UUID(payload.get("sub"))
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    # Create new tokens
    tokens = await create_tokens(user)

    # Rotate refresh token - revoke old, store new
    stored_token.revoked_at = datetime.utcnow()
    await store_refresh_token(
        db,
        user.id,
        tokens["refresh_token"],
        datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    await db.commit()

    # Set new refresh token cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens["refresh_token"],
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    return {
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/logout")
async def logout(
    response: Response,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Logout user and revoke refresh token."""
    refresh_token = request.cookies.get("refresh_token")

    if refresh_token:
        await revoke_refresh_token(db, refresh_token)

    # Clear cookie
    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
    )

    return {"message": "Successfully logged out"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    """Get current user info."""
    return current_user


@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)
):
    """Request password reset. Sends an email with a reset link."""
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()

    if user and user.is_active:
        # Generate a password reset token (JWT, 1 hour expiry)
        reset_token = create_access_token(
            subject=str(user.id),
            expires_delta=timedelta(hours=1),
            additional_claims={"type": "password_reset"},
        )
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"

        from app.services.email import email_service

        email_service.send(
            to=[user.email],
            subject=f"Reset your {settings.APP_NAME} password",
            html_body=f"""
            <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto;">
                <h2>Password Reset</h2>
                <p>Hi {user.full_name or user.email},</p>
                <p>Click the button below to reset your password. This link expires in 1 hour.</p>
                <a href="{reset_url}" style="display: inline-block; background: #4F46E5; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin: 16px 0;">Reset Password</a>
                <p style="color: #666; font-size: 14px;">If you didn't request this, you can safely ignore this email.</p>
            </div>
            """,
        )

    # Always return success to prevent email enumeration
    return {"message": "If the email exists, a reset link has been sent"}


@router.post("/reset-password")
async def reset_password(
    request: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
):
    """Reset password with token from email."""
    try:
        payload = decode_token(request.token)
        if payload.get("type") != "password_reset":
            raise HTTPException(status_code=400, detail="Invalid token type")
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=400, detail="Invalid token")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="User not found")

    user.hashed_password = get_password_hash(request.password)
    await db.commit()

    # Revoke all refresh tokens for security
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
        )
    )
    for token in result.scalars().all():
        token.revoked_at = datetime.utcnow()
    await db.commit()

    return {"message": "Password has been reset"}


@router.post("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Change password for authenticated user."""
    if not verify_password(request.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    current_user.hashed_password = get_password_hash(request.new_password)
    await db.commit()

    # Revoke all refresh tokens for security
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None)
        )
    )
    for token in result.scalars().all():
        token.revoked_at = datetime.utcnow()
    await db.commit()

    return {"message": "Password changed successfully"}


# Workspace routes
workspace_router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@workspace_router.post(
    "", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED
)
async def create_workspace(
    workspace_data: WorkspaceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new workspace."""
    # Check if slug is taken
    result = await db.execute(
        select(Workspace).where(Workspace.slug == workspace_data.slug)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workspace slug already taken",
        )

    workspace = Workspace(
        name=workspace_data.name,
        slug=workspace_data.slug,
        description=workspace_data.description,
        owner_id=current_user.id,
    )
    db.add(workspace)
    await db.flush()

    # Add creator as owner
    member = WorkspaceMember(
        user_id=current_user.id,
        workspace_id=workspace.id,
        role=WorkspaceMember.Role.OWNER,
    )
    db.add(member)
    await db.commit()
    await db.refresh(workspace)

    return WorkspaceResponse.model_validate(
        workspace, update={"member_count": 1, "user_role": "owner"}
    )


@workspace_router.get("", response_model=WorkspaceListResponse)
async def list_workspaces(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    skip: int = 0,
    limit: int = 100,
):
    """List workspaces for current user."""
    # Get workspaces where user is a member
    result = await db.execute(
        select(
            Workspace,
            WorkspaceMember.role,
            func.count(WorkspaceMember.user_id).label("member_count"),
        )
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(Workspace.is_active == True)
        .group_by(Workspace.id, WorkspaceMember.role)
        .offset(skip)
        .limit(limit)
    )

    workspaces = []
    for row in result:
        workspace, role, member_count = row
        workspaces.append(
            WorkspaceResponse.model_validate(
                workspace,
                update={"member_count": member_count, "user_role": role.value},
            )
        )

    # Get total count
    total_result = await db.execute(
        select(func.count(Workspace.id))
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(Workspace.is_active == True)
    )
    total = total_result.scalar() or 0

    return WorkspaceListResponse(workspaces=workspaces, total=total)


@workspace_router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get workspace by ID."""
    result = await db.execute(
        select(
            Workspace,
            WorkspaceMember.role,
            func.count(WorkspaceMember.user_id).label("member_count"),
        )
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(Workspace.id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .group_by(Workspace.id, WorkspaceMember.role)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    workspace, role, member_count = row
    return WorkspaceResponse.model_validate(
        workspace, update={"member_count": member_count, "user_role": role.value}
    )


@workspace_router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: UUID,
    workspace_data: WorkspaceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update workspace."""
    # Check if user is owner or admin
    result = await db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(Workspace.id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    workspace, role = row
    if role not in [WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    # Update fields
    update_data = workspace_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workspace, field, value)

    await db.commit()
    await db.refresh(workspace)

    return WorkspaceResponse.model_validate(
        workspace, update={"member_count": 1, "user_role": role.value}
    )


@workspace_router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete workspace (only owner)."""
    result = await db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(Workspace.id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    workspace, role = row
    if role != WorkspaceMember.Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can delete",
        )

    await db.delete(workspace)
    await db.commit()


# Workspace Members
@workspace_router.get(
    "/{workspace_id}/members", response_model=WorkspaceMemberListResponse
)
async def list_workspace_members(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    skip: int = 0,
    limit: int = 100,
):
    """List workspace members."""
    # Check access
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )

    # Get members
    result = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .offset(skip)
        .limit(limit)
    )

    members = []
    for member, user in result:
        members.append(
            WorkspaceMemberResponse.model_validate(
                member, update={"user": UserResponse.model_validate(user)}
            )
        )

    # Get total count
    total_result = await db.execute(
        select(func.count(WorkspaceMember.id)).where(
            WorkspaceMember.workspace_id == workspace_id
        )
    )
    total = total_result.scalar() or 0

    return WorkspaceMemberListResponse(members=members, total=total)


@workspace_router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_workspace_member(
    workspace_id: UUID,
    member_data: WorkspaceMemberCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Add member to workspace."""
    # Check if current user is admin/owner
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    current_member = result.scalar_one_or_none()

    if not current_member or current_member.role not in [
        WorkspaceMember.Role.OWNER,
        WorkspaceMember.Role.ADMIN,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    # Find user by email
    result = await db.execute(select(User).where(User.email == member_data.email))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Check if already member
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="User is already a member"
        )

    # Add member
    member = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user.id,
        role=WorkspaceMember.Role(member_data.role),
    )
    db.add(member)
    await db.commit()
    await db.refresh(member)

    return WorkspaceMemberResponse.model_validate(
        member, update={"user": UserResponse.model_validate(user)}
    )


@workspace_router.post("/{workspace_id}/invite", status_code=status.HTTP_200_OK)
async def invite_to_workspace(
    workspace_id: UUID,
    member_data: WorkspaceMemberCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Invite a user to the workspace. If they don't have an account, sends an invite email."""
    # Check permissions
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    current_member = result.scalar_one_or_none()
    if not current_member or current_member.role not in [
        WorkspaceMember.Role.OWNER,
        WorkspaceMember.Role.ADMIN,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    # Get workspace name
    result = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Check if user exists
    result = await db.execute(select(User).where(User.email == member_data.email))
    existing_user = result.scalar_one_or_none()

    if existing_user:
        # Check if already a member
        result = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == existing_user.id,
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="User is already a member")

        # Add directly
        member = WorkspaceMember(
            workspace_id=workspace_id,
            user_id=existing_user.id,
            role=WorkspaceMember.Role(member_data.role),
        )
        db.add(member)
        await db.commit()

        # Send notification email
        from app.services.email import email_service

        email_service.send(
            to=[existing_user.email],
            subject=f"You've been added to {workspace.name} on {settings.APP_NAME}",
            html_body=f"""
            <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto;">
                <h2>Workspace Invitation</h2>
                <p>Hi {existing_user.full_name or existing_user.email},</p>
                <p>{current_user.full_name or current_user.email} has added you to the <strong>{workspace.name}</strong> workspace on {settings.APP_NAME}.</p>
                <a href="{settings.FRONTEND_URL}/dashboards" style="display: inline-block; background: #4F46E5; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin: 16px 0;">Open Dashboard</a>
            </div>
            """,
        )
        return {"message": f"{existing_user.email} has been added to the workspace"}
    else:
        # Send invite email for new user
        from app.services.email import email_service

        invite_url = f"{settings.FRONTEND_URL}/register?email={member_data.email}&workspace={workspace_id}"
        email_service.send(
            to=[member_data.email],
            subject=f"You're invited to {workspace.name} on {settings.APP_NAME}",
            html_body=f"""
            <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto;">
                <h2>You're Invited!</h2>
                <p>{current_user.full_name or current_user.email} has invited you to join the <strong>{workspace.name}</strong> workspace on {settings.APP_NAME}.</p>
                <a href="{invite_url}" style="display: inline-block; background: #4F46E5; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin: 16px 0;">Create Account</a>
                <p style="color: #666; font-size: 14px;">After creating your account, you'll be added to the workspace automatically.</p>
            </div>
            """,
        )
        return {"message": f"Invitation sent to {member_data.email}"}


@workspace_router.patch(
    "/{workspace_id}/members/{member_id}", response_model=WorkspaceMemberResponse
)
async def update_workspace_member(
    workspace_id: UUID,
    member_id: UUID,
    member_data: WorkspaceMemberUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update workspace member role."""
    # Check permissions
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    current_member = result.scalar_one_or_none()

    if not current_member or current_member.role not in [
        WorkspaceMember.Role.OWNER,
        WorkspaceMember.Role.ADMIN,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    # Get target member
    result = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.id == member_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )

    member, user = row

    # Can't change owner role
    if member.role == WorkspaceMember.Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change owner role"
        )

    # Can't promote to owner
    if member_data.role == WorkspaceMember.Role.OWNER.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot promote to owner"
        )

    member.role = WorkspaceMember.Role(member_data.role)
    await db.commit()
    await db.refresh(member)

    return WorkspaceMemberResponse.model_validate(
        member, update={"user": UserResponse.model_validate(user)}
    )


@workspace_router.delete(
    "/{workspace_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def remove_workspace_member(
    workspace_id: UUID,
    member_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Remove member from workspace."""
    # Check permissions
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    current_member = result.scalar_one_or_none()

    if not current_member or current_member.role not in [
        WorkspaceMember.Role.OWNER,
        WorkspaceMember.Role.ADMIN,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    # Get target member
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.id == member_id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )

    # Can't remove owner
    if member.role == WorkspaceMember.Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove owner"
        )

    await db.delete(member)
    await db.commit()
