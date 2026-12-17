from datetime import datetime

from pydantic import BaseModel, Field


class AIProcessRequest(BaseModel):
    force: bool = False


class AIDescribeResponse(BaseModel):
    image_id: int
    ai_status: str
    ai_description: str
    ai_summary: str
    ai_model: str | None
    ai_processed_at: datetime | None
    cached: bool = False


class AITagsResponse(BaseModel):
    image_id: int
    ai_status: str
    ai_tags: list[str]
    ai_model: str | None
    ai_processed_at: datetime | None
    cached: bool = False


class AIClassifyResponse(BaseModel):
    image_id: int
    ai_status: str
    ai_categories: list[str]
    ai_model: str | None
    ai_processed_at: datetime | None
    cached: bool = False


class AIResultsResponse(BaseModel):
    image_id: int
    ai_status: str
    ai_description: str | None
    ai_summary: str | None
    ai_tags: list[str] = Field(default_factory=list)
    ai_categories: list[str] = Field(default_factory=list)
    ai_error: str | None
    ai_model: str | None
    ai_processed_at: datetime | None
