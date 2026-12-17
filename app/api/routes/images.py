from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.category import Category
from app.models.image import Image as ImageModel
from app.models.user import User
from app.schemas.image import (
    BulkImageCategoriesRequest,
    BulkImageDeleteRequest,
    BulkImageStatusRequest,
    BulkOperationResponse,
    ImageFilterParams,
    ImageMetadataResponse,
    ImageUpdate,
    PaginatedImageResponse,
)
from app.services.image_service import (
    bulk_assign_categories,
    bulk_delete_images,
    bulk_update_image_status,
    get_image_for_user,
    list_images,
    remove_local_file,
    save_uploaded_image,
    serialize_image_metadata,
    set_image_active_status,
)
from app.tasks.image_tasks import process_image_background

router = APIRouter(
    prefix="/images",
    tags=["Images"],
)


@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED,
)
async def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    category_ids: list[int] = Form(default=[]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a new image owned by the authenticated user."""
    categories = []

    if category_ids:
        category_result = await db.execute(
            select(Category).where(Category.id.in_(set(category_ids)))
        )
        categories = category_result.scalars().all()

        if len(categories) != len(set(category_ids)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more categories not found",
            )

    file_data = await save_uploaded_image(file)

    image = ImageModel(
        filename=file_data["filename"] or file_data["stored_filename"],
        file_path=file_data["file_path"],
        file_size=file_data["file_size"],
        mime_type=file_data["mime_type"],
        width=file_data["width"],
        height=file_data["height"],
        user_id=current_user.id,
        categories=categories,
        processing_status="pending",
    )

    db.add(image)

    try:
        await db.commit()
        await db.refresh(image)
    except Exception:
        await db.rollback()
        Path(file_data["absolute_path"]).unlink(missing_ok=True)
        raise

    background_tasks.add_task(
        process_image_background,
        image.id,
        file_data["absolute_path"],
    )

    return {
        "message": "Image uploaded successfully",
        "image_id": image.id,
        "filename": image.filename,
        "file_url": f"/static/{image.file_path}",
        "processing_status": image.processing_status,
    }


@router.get("/", response_model=PaginatedImageResponse)
async def get_images(
    filters: Annotated[ImageFilterParams, Query()],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List images with pagination, search, filtering, and sorting."""
    return await list_images(db, current_user, filters)


@router.post("/bulk/status", response_model=BulkOperationResponse)
async def bulk_set_status(
    payload: BulkImageStatusRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Activate or deactivate multiple images."""
    updated_ids = await bulk_update_image_status(
        db, payload.image_ids, payload.is_active, current_user
    )
    action = "activated" if payload.is_active else "deactivated"
    return BulkOperationResponse(
        message=f"Images {action} successfully",
        affected_count=len(updated_ids),
        image_ids=updated_ids,
    )


@router.post("/bulk/categories", response_model=BulkOperationResponse)
async def bulk_set_categories(
    payload: BulkImageCategoriesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Assign categories to multiple images."""
    updated_ids = await bulk_assign_categories(
        db, payload.image_ids, payload.category_ids, current_user
    )
    return BulkOperationResponse(
        message="Categories updated successfully",
        affected_count=len(updated_ids),
        image_ids=updated_ids,
    )


@router.post("/bulk/delete", response_model=BulkOperationResponse)
async def bulk_delete(
    payload: BulkImageDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete multiple images and clean up local files."""
    deleted_ids = await bulk_delete_images(db, payload.image_ids, current_user)
    return BulkOperationResponse(
        message="Images deleted successfully",
        affected_count=len(deleted_ids),
        image_ids=deleted_ids,
    )


@router.get("/{image_id}")
async def get_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve an image by ID."""
    image = await get_image_for_user(
        db, image_id, current_user, load_categories=True
    )
    return {
        "id": image.id,
        "filename": image.filename,
        "file_url": f"/static/{image.file_path}",
        "thumbnail_url": (
            f"/static/{image.thumbnail_path}"
            if image.thumbnail_path
            else None
        ),
        "file_size": image.file_size,
        "mime_type": image.mime_type,
        "width": image.width,
        "height": image.height,
        "is_active": image.is_active,
        "processing_status": image.processing_status,
        "categories": [category.name for category in image.categories],
    }


@router.get("/{image_id}/metadata", response_model=ImageMetadataResponse)
async def get_image_metadata(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve detailed metadata for an image."""
    image = await get_image_for_user(
        db, image_id, current_user, load_categories=True
    )
    return serialize_image_metadata(image)


@router.patch("/{image_id}")
async def update_image(
    image_id: int,
    image_data: ImageUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update image filename or active status."""
    image = await get_image_for_user(db, image_id, current_user)

    update_data = image_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(image, key, value)

    await db.commit()
    await db.refresh(image)

    return {
        "message": "Image updated successfully",
        "id": image.id,
        "filename": image.filename,
        "is_active": image.is_active,
    }


@router.patch("/{image_id}/activate")
async def activate_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Activate an image."""
    image = await set_image_active_status(db, image_id, True, current_user)
    return {
        "message": "Image activated successfully",
        "id": image.id,
        "is_active": image.is_active,
    }


@router.patch("/{image_id}/deactivate")
async def deactivate_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate an image."""
    image = await set_image_active_status(db, image_id, False, current_user)
    return {
        "message": "Image deactivated successfully",
        "id": image.id,
        "is_active": image.is_active,
    }


@router.delete(
    "/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an image and remove its local files."""
    image = await get_image_for_user(db, image_id, current_user)

    file_paths = [image.file_path, image.thumbnail_path]

    await db.delete(image)
    await db.commit()

    for file_path in file_paths:
        await run_in_threadpool(remove_local_file, file_path)

    return None
