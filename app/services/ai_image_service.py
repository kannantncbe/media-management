from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.image import Image as ImageModel
from app.models.user import User
from app.schemas.ai import (
    AIClassifyResponse,
    AIDescribeResponse,
    AIResultsResponse,
    AITagsResponse,
)
from app.services.ai_provider import ImageAIProvider
from app.services.gemini_service import prepare_image_for_ai
from app.services.image_service import STATIC_DIR, get_image_for_user

TResult = TypeVar("TResult")


def _resolve_existing_image_path(relative_path: str) -> Path:
    root = STATIC_DIR.resolve()
    target = (root / relative_path).resolve()
    if target != root and root not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image storage path",
        )
    if not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image file not found on disk",
        )
    return target


async def _execute_ai_operation(
    db: AsyncSession,
    image: ImageModel,
    operation: Callable[[bytes, str], Awaitable[TResult]],
) -> TResult:
    if image.ai_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI processing is already in progress for this image",
        )

    abs_path = _resolve_existing_image_path(image.thumbnail_path)

    image.ai_status = "processing"
    image.ai_error = None
    await db.commit()

    try:
        image_bytes, mime_type = await run_in_threadpool(
            prepare_image_for_ai, abs_path
        )
        result = await operation(image_bytes, mime_type)
    except HTTPException as exc:
        image.ai_status = "failed"
        image.ai_error = str(exc.detail)[:500]
        await db.commit()
        raise
    except Exception:
        image.ai_status = "failed"
        image.ai_error = "Unexpected AI processing failure"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected AI processing failure",
        )

    return result


async def describe_image_for_user(
    db: AsyncSession,
    image_id: int,
    current_user: User,
    provider: ImageAIProvider,
    force: bool = False,
) -> AIDescribeResponse:
    """Generate or return cached AI description and summary for an image."""
    image = await get_image_for_user(db, image_id, current_user)

    if not force and image.ai_description and image.ai_summary:
        return AIDescribeResponse(
            image_id=image.id,
            ai_status=image.ai_status,
            ai_description=image.ai_description,
            ai_summary=image.ai_summary,
            ai_model=image.ai_model,
            ai_processed_at=image.ai_processed_at,
            cached=True,
        )

    result = await _execute_ai_operation(db, image, provider.describe_image)

    image.ai_description = result.description
    image.ai_summary = result.summary
    image.ai_status = "completed"
    image.ai_error = None
    image.ai_model = result.model
    image.ai_processed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(image)

    return AIDescribeResponse(
        image_id=image.id,
        ai_status=image.ai_status,
        ai_description=image.ai_description,
        ai_summary=image.ai_summary,
        ai_model=image.ai_model,
        ai_processed_at=image.ai_processed_at,
        cached=False,
    )


async def generate_tags_for_user(
    db: AsyncSession,
    image_id: int,
    current_user: User,
    provider: ImageAIProvider,
    force: bool = False,
) -> AITagsResponse:
    """Generate or return cached AI tags for an image."""
    image = await get_image_for_user(db, image_id, current_user)

    if not force and image.ai_tags:
        return AITagsResponse(
            image_id=image.id,
            ai_status=image.ai_status,
            ai_tags=image.ai_tags,
            ai_model=image.ai_model,
            ai_processed_at=image.ai_processed_at,
            cached=True,
        )

    result = await _execute_ai_operation(db, image, provider.generate_tags)

    image.ai_tags = result.tags
    image.ai_status = "completed"
    image.ai_error = None
    image.ai_model = result.model
    image.ai_processed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(image)

    return AITagsResponse(
        image_id=image.id,
        ai_status=image.ai_status,
        ai_tags=image.ai_tags or [],
        ai_model=image.ai_model,
        ai_processed_at=image.ai_processed_at,
        cached=False,
    )


async def classify_image_for_user(
    db: AsyncSession,
    image_id: int,
    current_user: User,
    provider: ImageAIProvider,
    force: bool = False,
) -> AIClassifyResponse:
    """Generate or return cached AI category suggestions for an image."""
    image = await get_image_for_user(db, image_id, current_user)

    if not force and image.ai_categories:
        return AIClassifyResponse(
            image_id=image.id,
            ai_status=image.ai_status,
            ai_categories=image.ai_categories,
            ai_model=image.ai_model,
            ai_processed_at=image.ai_processed_at,
            cached=True,
        )

    result = await _execute_ai_operation(db, image, provider.classify_image)

    image.ai_categories = result.categories
    image.ai_status = "completed"
    image.ai_error = None
    image.ai_model = result.model
    image.ai_processed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(image)

    return AIClassifyResponse(
        image_id=image.id,
        ai_status=image.ai_status,
        ai_categories=image.ai_categories or [],
        ai_model=image.ai_model,
        ai_processed_at=image.ai_processed_at,
        cached=False,
    )


async def get_ai_results_for_user(
    db: AsyncSession,
    image_id: int,
    current_user: User,
) -> AIResultsResponse:
    """Return all stored AI metadata and status for an image."""
    image = await get_image_for_user(db, image_id, current_user)
    return AIResultsResponse(
        image_id=image.id,
        ai_status=image.ai_status,
        ai_description=image.ai_description,
        ai_summary=image.ai_summary,
        ai_tags=image.ai_tags or [],
        ai_categories=image.ai_categories or [],
        ai_error=image.ai_error,
        ai_model=image.ai_model,
        ai_processed_at=image.ai_processed_at,
    )
