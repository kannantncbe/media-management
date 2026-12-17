
import math
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import aiofiles
from fastapi import HTTPException, UploadFile, status
from PIL import Image as PILImage, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.models.category import Category
from app.models.image import Image as ImageModel
from app.models.user import User
from app.schemas.image import (
    ImageFilterParams,
    ImageListItemResponse,
    ImageMetadataResponse,
    PaginatedImageResponse,
)


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

ORIGINAL_DIR = STATIC_DIR / "images" / "originals"

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp"
}


def validate_image(content: bytes):

    try:
        with PILImage.open(BytesIO(content)) as image:

            image_format = image.format

            if image_format not in ALLOWED_FORMATS:
                raise ValueError("Unsupported image format")

            image.verify()

        with PILImage.open(BytesIO(content)) as image:

            width, height = image.size

        return image_format, width, height

    except (UnidentifiedImageError, OSError):
        raise ValueError("Invalid image file")


async def save_uploaded_image(file: UploadFile):

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Empty file is not allowed"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 5 MB"
        )

    try:
        image_format, width, height = await run_in_threadpool(
            validate_image,
            content
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    extension = ALLOWED_FORMATS[image_format]

    unique_filename = f"{uuid4().hex}{extension}"

    ORIGINAL_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = ORIGINAL_DIR / unique_filename

    try:
        async with aiofiles.open(file_path, "wb") as image_file:
            await image_file.write(content)

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to save image"
        )

    return {
        "filename": file.filename,
        "stored_filename": unique_filename,
        "file_path": f"images/originals/{unique_filename}",
        "absolute_path": str(file_path),
        "file_size": len(content),
        "mime_type": f"image/{image_format.lower()}",
        "width": width,
        "height": height
    }


def remove_local_file(relative_path: str | None) -> None:
    """Safely remove a file inside STATIC_DIR, preventing path traversal."""
    if not relative_path:
        return

    root = STATIC_DIR.resolve()
    target = (root / relative_path).resolve()

    if target != root and root not in target.parents:
        raise ValueError("Invalid storage path")

    target.unlink(missing_ok=True)


def ensure_image_access(image: ImageModel, current_user: User) -> None:
    """Verify that the current user owns the image or has admin privileges."""
    if image.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this image",
        )


def serialize_image_list_item(image: ImageModel) -> ImageListItemResponse:
    """Convert an Image ORM instance into an ImageListItemResponse."""
    return ImageListItemResponse(
        id=image.id,
        filename=image.filename,
        file_url=f"/static/{image.file_path}",
        thumbnail_url=(
            f"/static/{image.thumbnail_path}" if image.thumbnail_path else None
        ),
        file_size=image.file_size,
        mime_type=image.mime_type,
        is_active=image.is_active,
        processing_status=image.processing_status,
        user_id=image.user_id,
        created_at=image.created_at,
        categories=[category.name for category in image.categories],
    )


def serialize_image_metadata(image: ImageModel) -> ImageMetadataResponse:
    """Convert an Image ORM instance into a detailed ImageMetadataResponse."""
    return ImageMetadataResponse(
        id=image.id,
        filename=image.filename,
        file_path=image.file_path,
        thumbnail_path=image.thumbnail_path,
        file_url=f"/static/{image.file_path}",
        thumbnail_url=(
            f"/static/{image.thumbnail_path}" if image.thumbnail_path else None
        ),
        file_size=image.file_size,
        mime_type=image.mime_type,
        width=image.width,
        height=image.height,
        is_active=image.is_active,
        processing_status=image.processing_status,
        user_id=image.user_id,
        created_at=image.created_at,
        categories=[category.name for category in image.categories],
    )


async def list_images(
    db: AsyncSession,
    current_user: User,
    filters: ImageFilterParams,
) -> PaginatedImageResponse:
    """List images with pagination, search, filtering, and sorting."""
    query = select(ImageModel)

    if current_user.role != "admin":
        if filters.owner_id is not None and filters.owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view other users' images",
            )
        query = query.where(ImageModel.user_id == current_user.id)
    elif filters.owner_id is not None:
        query = query.where(ImageModel.user_id == filters.owner_id)

    if filters.search and filters.search.strip():
        escaped = (
            filters.search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        query = query.where(ImageModel.filename.ilike(f"%{escaped}%", escape="\\"))

    if filters.category_id is not None:
        query = query.where(
            ImageModel.categories.any(Category.id == filters.category_id)
        )

    if filters.processing_status is not None:
        query = query.where(ImageModel.processing_status == filters.processing_status)

    if filters.is_active is not None:
        query = query.where(ImageModel.is_active == filters.is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()

    sort_columns = {
        "created_at": ImageModel.created_at,
        "filename": ImageModel.filename,
        "file_size": ImageModel.file_size,
    }
    sort_col = sort_columns[filters.sort_by]
    order_expr = sort_col.asc() if filters.sort_order == "asc" else sort_col.desc()

    paginated_query = (
        query.options(selectinload(ImageModel.categories))
        .order_by(order_expr, ImageModel.id.desc())
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    )

    result = await db.execute(paginated_query)
    images = result.scalars().all()

    total_pages = math.ceil(total / filters.page_size) if total > 0 else 0

    return PaginatedImageResponse(
        items=[serialize_image_list_item(img) for img in images],
        total=total,
        page=filters.page,
        page_size=filters.page_size,
        total_pages=total_pages,
    )


async def get_image_for_user(
    db: AsyncSession,
    image_id: int,
    current_user: User,
    load_categories: bool = False,
) -> ImageModel:
    """Fetch an image by ID and enforce owner-or-admin authorization."""
    query = select(ImageModel).where(ImageModel.id == image_id)
    if load_categories:
        query = query.options(selectinload(ImageModel.categories))

    result = await db.execute(query)
    image = result.scalar_one_or_none()

    if image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )

    ensure_image_access(image, current_user)
    return image


async def set_image_active_status(
    db: AsyncSession,
    image_id: int,
    is_active: bool,
    current_user: User,
) -> ImageModel:
    """Activate or deactivate a single image."""
    image = await get_image_for_user(db, image_id, current_user)
    image.is_active = is_active
    await db.commit()
    await db.refresh(image)
    return image


async def _get_authorized_images_for_bulk(
    db: AsyncSession,
    image_ids: list[int],
    current_user: User,
    load_categories: bool = False,
) -> list[ImageModel]:
    """Fetch and authorize all target images before performing a bulk mutation."""
    unique_ids = list(dict.fromkeys(image_ids))
    query = select(ImageModel).where(ImageModel.id.in_(unique_ids))
    if load_categories:
        query = query.options(selectinload(ImageModel.categories))

    result = await db.execute(query)
    images = list(result.scalars().all())

    found_ids = {img.id for img in images}
    missing_ids = [img_id for img_id in unique_ids if img_id not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Images not found: {missing_ids}",
        )

    for image in images:
        ensure_image_access(image, current_user)

    return images


async def bulk_update_image_status(
    db: AsyncSession,
    image_ids: list[int],
    is_active: bool,
    current_user: User,
) -> list[int]:
    """Activate or deactivate multiple images."""
    images = await _get_authorized_images_for_bulk(db, image_ids, current_user)
    for image in images:
        image.is_active = is_active

    await db.commit()
    return [image.id for image in images]


async def bulk_assign_categories(
    db: AsyncSession,
    image_ids: list[int],
    category_ids: list[int],
    current_user: User,
) -> list[int]:
    """Assign categories to multiple images."""
    images = await _get_authorized_images_for_bulk(
        db, image_ids, current_user, load_categories=True
    )

    categories: list[Category] = []
    if category_ids:
        unique_cat_ids = set(category_ids)
        cat_result = await db.execute(
            select(Category).where(Category.id.in_(unique_cat_ids))
        )
        categories = list(cat_result.scalars().all())
        if len(categories) != len(unique_cat_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more categories not found",
            )

    for image in images:
        image.categories = list(categories)

    await db.commit()
    return [image.id for image in images]


async def bulk_delete_images(
    db: AsyncSession,
    image_ids: list[int],
    current_user: User,
) -> list[int]:
    """Delete multiple images and remove their physical files."""
    images = await _get_authorized_images_for_bulk(db, image_ids, current_user)
    deleted_ids = [image.id for image in images]
    file_paths = [
        path
        for image in images
        for path in (image.file_path, image.thumbnail_path)
        if path
    ]

    for image in images:
        await db.delete(image)
    await db.commit()

    for file_path in file_paths:
        await run_in_threadpool(remove_local_file, file_path)

    return deleted_ids
