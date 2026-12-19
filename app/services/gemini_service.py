import asyncio
import json
import logging
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, status
from google import genai
from google.genai import types
from google.genai.errors import APIError
from PIL import Image as PILImage, ImageOps
from pydantic import BaseModel, Field, ValidationError

from app.core.config import settings
from app.services.ai_provider import (
    ImageClassificationResult,
    ImageDescriptionResult,
    ImageTagsResult,
)

logger = logging.getLogger(__name__)


class _DescribePayload(BaseModel):
    description: str = Field(min_length=1)
    summary: str = Field(min_length=1)


class _TagsPayload(BaseModel):
    tags: list[str] = Field(default_factory=list)


class _ClassifyPayload(BaseModel):
    categories: list[str] = Field(default_factory=list)
    primary_category: str | None = None


def prepare_image_for_ai(
    file_path: Path,
    max_dimension: int = settings.AI_IMAGE_MAX_DIMENSION,
) -> tuple[bytes, str]:
    """Resize and compress an image to WebP bytes before sending to Gemini."""
    with PILImage.open(file_path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        img.thumbnail((max_dimension, max_dimension))

        buffer = BytesIO()
        img.save(buffer, format="WEBP", quality=85)
        return buffer.getvalue(), "image/webp"


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _normalize_string_list(values: list[str], limit: int = 15) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for item in values:
        cleaned = item.strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
        if len(normalized) >= limit:
            break
    return normalized


class GeminiImageProvider:
    """Google Gemini implementation of ImageAIProvider using google-genai."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or settings.GEMINI_MODEL
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not settings.GEMINI_API_KEY:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini API key is not configured",
            )
        if self._client is None:
            self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
        return self._client

    async def _generate_json(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        schema: type[BaseModel],
    ) -> dict:
        client = self._get_client()

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.2,
            media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW
        )
        contents = [
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            prompt,
        ]

        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=self.model_name,
                    contents=contents,
                    config=config,
                ),
                timeout=settings.GEMINI_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning("Gemini request timed out (model=%s)", self.model_name)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="AI processing timed out",
            )
        except APIError as exc:
            logger.warning(
                "Gemini APIError (code=%s, status=%s): %s",
                exc.code,
                exc.status,
                exc.message,
            )
            if exc.code == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="AI provider rate limit or quota exceeded. Please try again later.",
                )
            if exc.code in (401, 403):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="AI provider authentication failed",
                )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI provider request failed",
            )
        except Exception as exc:
            logger.error("Unexpected Gemini error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI provider encountered an unexpected error",
            )

        raw_text = getattr(response, "text", None) or ""
        if not raw_text.strip():
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI provider returned an empty response",
            )

        try:
            parsed = json.loads(_strip_json_fences(raw_text))
            validated = schema.model_validate(parsed)
            return validated.model_dump()
        except (json.JSONDecodeError, ValidationError):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI provider returned invalid structured output",
            )

    async def describe_image(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageDescriptionResult:
        prompt = "Return JSON: detailed 'description' and 1-sentence 'summary'."
        data = await self._generate_json(
            image_bytes, mime_type, prompt, _DescribePayload
        )
        return ImageDescriptionResult(
            description=data["description"].strip(),
            summary=data["summary"].strip(),
            model=self.model_name,
        )

    async def generate_tags(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageTagsResult:
        prompt = "Return JSON 'tags': 5-10 lowercase descriptive keywords."
        data = await self._generate_json(
            image_bytes, mime_type, prompt, _TagsPayload
        )
        return ImageTagsResult(
            tags=_normalize_string_list(data["tags"], limit=15),
            model=self.model_name,
        )

    async def classify_image(
        self,
        image_bytes: bytes,
        mime_type: str,
    ) -> ImageClassificationResult:
        prompt = "Return JSON: 1-5 broad 'categories' and 'primary_category'."
        data = await self._generate_json(
            image_bytes, mime_type, prompt, _ClassifyPayload
        )
        categories = _normalize_string_list(data["categories"], limit=5)
        primary = (
            data["primary_category"].strip().lower()
            if data.get("primary_category")
            else (categories[0] if categories else None)
        )
        if primary and primary not in categories:
            categories.insert(0, primary)
        return ImageClassificationResult(
            categories=categories[:5],
            primary_category=primary,
            model=self.model_name,
        )


def get_ai_provider() -> GeminiImageProvider:
    """FastAPI dependency returning the configured ImageAIProvider."""
    return GeminiImageProvider()
