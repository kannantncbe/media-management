from fastapi import HTTPException, status
from jwt.exceptions import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    decode_email_verification_token,
    decode_password_reset_token,
    hash_password,
    password_fingerprint,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import UserRegister


async def register_user(db: AsyncSession, user_data: UserRegister) -> User:
    """Register a new standard user with an Argon2-hashed password."""
    normalized_email = str(user_data.email).strip().lower()

    user = User(
        email=normalized_email,
        full_name=user_data.full_name.strip(),
        hashed_password=hash_password(user_data.password),
        role="user",
        is_verified=False,
    )
    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    await db.refresh(user)
    return user


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User:
    """Verify user credentials and return the active User."""
    normalized_email = email.strip().lower()

    result = await db.execute(
        select(User).where(User.email == normalized_email)
    )
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    return user


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    """Fetch a user by normalized email address."""
    normalized_email = email.strip().lower()
    result = await db.execute(
        select(User).where(User.email == normalized_email)
    )
    return result.scalar_one_or_none()


async def verify_user_email(db: AsyncSession, token: str) -> str:
    """Validate an email verification token and mark the user as verified."""
    invalid_exc = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired verification token",
    )

    try:
        payload = decode_email_verification_token(token)
        user_id = int(payload["sub"])
        token_email = str(payload["email"]).strip().lower()
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise invalid_exc

    user = await db.get(User, user_id)
    if user is None or user.email.lower() != token_email:
        raise invalid_exc

    if user.is_verified:
        return "Email is already verified"

    user.is_verified = True
    await db.commit()
    return "Email verified successfully"


async def reset_user_password(
    db: AsyncSession,
    token: str,
    new_password: str,
) -> str:
    """Validate a single-use password reset token and update the password."""
    invalid_exc = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired password reset token",
    )

    try:
        payload = decode_password_reset_token(token)
        user_id = int(payload["sub"])
        token_fp = str(payload["pwd_fp"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise invalid_exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise invalid_exc

    # Ensure token has not already been invalidated by a prior password change
    if password_fingerprint(user.hashed_password) != token_fp:
        raise invalid_exc

    user.hashed_password = hash_password(new_password)
    await db.commit()
    return "Password has been reset successfully"
