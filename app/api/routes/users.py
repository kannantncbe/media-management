
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies.auth import get_current_user, require_admin
from app.core.security import hash_password
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse
)

from sqlalchemy.orm import selectinload
from app.models.image import Image

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


def _ensure_owner_or_admin(target_user_id: int, current_user: User) -> None:
    if current_user.id != target_user_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this user",
        )


# CREATE USER (Admin only)
@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):

    user = User(
        email=str(user_data.email).strip().lower(),
        full_name=user_data.full_name.strip(),
        hashed_password=hash_password(user_data.password),
        role=user_data.role,
    )

    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    await db.refresh(user)

    return user


# GET ALL USERS (Admin only)
@router.get(
    "/",
    response_model=list[UserResponse]
)
async def get_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):

    query = select(User).order_by(User.id)

    result = await db.execute(query)

    users = result.scalars().all()

    return users


# GET USER BY ID (Owner or Admin)
@router.get(
    "/{user_id}",
    response_model=UserResponse
)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_owner_or_admin(user_id, current_user)

    query = select(User).where(
        User.id == user_id
    )

    result = await db.execute(query)

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return user


# UPDATE USER (Owner or Admin)
@router.patch(
    "/{user_id}",
    response_model=UserResponse
)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_owner_or_admin(user_id, current_user)

    # Find user
    query = select(User).where(
        User.id == user_id
    )

    result = await db.execute(query)

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # Extract only supplied fields
    update_data = user_data.model_dump(
        exclude_unset=True
    )

    if current_user.role != "admin" and (
        "role" in update_data or "is_active" in update_data
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can update role or active status",
        )

    if "email" in update_data:
        update_data["email"] = str(update_data["email"]).strip().lower()

    # Update user attributes
    for key, value in update_data.items():
        setattr(user, key, value)

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    await db.refresh(user)

    return user

# DELETE USER (Admin only)
@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):

    query = select(User).where(
        User.id == user_id
    )

    result = await db.execute(query)

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    await db.delete(user)

    await db.commit()

    return None

@router.get("/{user_id}/images")
async def get_user_images(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_owner_or_admin(user_id, current_user)
    
    query = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.images)
            .selectinload(Image.categories)
        )
    )

    result = await db.execute(query)

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "images": [
            {
                "id": image.id,
                "filename": image.filename,
                "categories": [
                    category.name
                    for category in image.categories
                ]
            }
            for image in user.images
        ]
    }