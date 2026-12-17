from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.ai import (
    AIClassifyResponse,
    AIDescribeResponse,
    AIResultsResponse,
    AITagsResponse,
)
from app.services.ai_image_service import (
    classify_image_for_user,
    describe_image_for_user,
    generate_tags_for_user,
    get_ai_results_for_user,
)
from app.services.ai_provider import ImageAIProvider
from app.services.gemini_service import get_ai_provider

router = APIRouter(
    prefix="/ai/images",
    tags=["AI Image Features"],
)


@router.post("/{image_id}/describe", response_model=AIDescribeResponse)
async def describe_image(
    image_id: int,
    force: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: ImageAIProvider = Depends(get_ai_provider),
):
    """Generate a detailed description and content summary for an image."""
    return await describe_image_for_user(
        db=db,
        image_id=image_id,
        current_user=current_user,
        provider=provider,
        force=force,
    )


@router.post("/{image_id}/generate-tags", response_model=AITagsResponse)
async def generate_image_tags(
    image_id: int,
    force: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: ImageAIProvider = Depends(get_ai_provider),
):
    """Generate automatic descriptive tags for an image."""
    return await generate_tags_for_user(
        db=db,
        image_id=image_id,
        current_user=current_user,
        provider=provider,
        force=force,
    )


@router.post("/{image_id}/classify", response_model=AIClassifyResponse)
async def classify_image(
    image_id: int,
    force: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: ImageAIProvider = Depends(get_ai_provider),
):
    """Generate category suggestions for an image."""
    return await classify_image_for_user(
        db=db,
        image_id=image_id,
        current_user=current_user,
        provider=provider,
        force=force,
    )


@router.get("/{image_id}/results", response_model=AIResultsResponse)
async def get_ai_results(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve stored AI metadata and processing status for an image."""
    return await get_ai_results_for_user(
        db=db,
        image_id=image_id,
        current_user=current_user,
    )
