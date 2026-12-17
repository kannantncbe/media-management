from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.core.security import (
    create_access_token,
    create_email_verification_token,
    create_password_reset_token,
)
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.auth import (
    EmailOnlyRequest,
    EmailVerificationRequest,
    MessageResponse,
    ResetPasswordRequest,
    TokenResponse,
    UserRegister,
)
from app.schemas.user import UserResponse
from app.services.auth_service import (
    authenticate_user,
    get_user_by_email,
    register_user,
    reset_user_password,
    verify_user_email,
)
from app.services.email_service import (
    send_password_reset_email,
    send_verification_email,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    user_data: UserRegister,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user account and queue a confirmation email."""
    user = await register_user(db, user_data)
    verification_token = create_email_verification_token(user.id, user.email)
    background_tasks.add_task(
        send_verification_email,
        user.email,
        user.full_name,
        verification_token,
    )
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Authenticate with email (as username) and password to obtain a JWT."""
    user = await authenticate_user(db, form_data.username, form_data.password)
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"role": user.role},
    )
    return TokenResponse(access_token=access_token, token_type="bearer")


@router.get(
    "/me",
    response_model=UserResponse,
)
async def read_current_user(
    current_user: User = Depends(get_current_user),
):
    """Return the currently authenticated user."""
    return current_user


@router.post(
    "/verify-email",
    response_model=MessageResponse,
)
async def verify_email(
    payload: EmailVerificationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify a user's email address using a verification token."""
    message = await verify_user_email(db, payload.token)
    return MessageResponse(message=message)


@router.get(
    "/verify-email",
    response_model=MessageResponse,
)
async def verify_email_from_link(
    token: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
):
    """Verify a user's email address via link query parameter."""
    message = await verify_user_email(db, token)
    return MessageResponse(message=message)


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
)
async def resend_verification(
    payload: EmailOnlyRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Resend verification email if the account exists and is unverified."""
    user = await get_user_by_email(db, str(payload.email))
    if user is not None and user.is_active and not user.is_verified:
        token = create_email_verification_token(user.id, user.email)
        background_tasks.add_task(
            send_verification_email,
            user.email,
            user.full_name,
            token,
        )
    return MessageResponse(
        message="If an unverified account with that email exists, a verification email has been sent."
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
)
async def forgot_password(
    payload: EmailOnlyRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a password reset email for an active account."""
    user = await get_user_by_email(db, str(payload.email))
    if user is not None and user.is_active:
        token = create_password_reset_token(user.id, user.hashed_password)
        background_tasks.add_task(
            send_password_reset_email,
            user.email,
            user.full_name,
            token,
        )
    return MessageResponse(
        message="If an account with that email exists, a password reset link has been sent."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """Reset a user's password using a valid password reset token."""
    message = await reset_user_password(db, payload.token, payload.new_password)
    return MessageResponse(message=message)
