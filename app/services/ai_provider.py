from typing import Protocol

from pydantic import BaseModel, Field


class ImageDescriptionResult(BaseModel):
    description: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    model: str


class ImageTagsResult(BaseModel):
    tags: list[str] = Field(default_factory=list)
    model: str


class ImageClassificationResult(BaseModel):
    categories: list[str] = Field(default_factory=list)
    primary_category: str | None = None
    model: str


class ImageAIProvider(Protocol):
    """Provider-agnostic interface for AI-powered image understanding."""

    async def describe_image(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageDescriptionResult:
        ...

    async def generate_tags(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageTagsResult:
        ...

    async def classify_image(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageClassificationResult:
        ...
