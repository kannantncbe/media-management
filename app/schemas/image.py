from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ProcessingStatus = Literal["pending", "processing", "completed", "failed"]
ImageSortField = Literal["created_at", "filename", "file_size"]
SortOrder = Literal["asc", "desc"]


class ImageResponse(BaseModel):

    id: int
    filename: str

    file_path: str
    thumbnail_path: str | None

    file_size: int
    mime_type: str

    width: int | None
    height: int | None

    processing_status: str

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class ImageUpdate(BaseModel):

    filename: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )

    is_active: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_update(cls, values):

        if isinstance(values, dict):

            if not values:
                raise ValueError("At least one field is required")

            if any(value is None for value in values.values()):
                raise ValueError("Null values are not allowed")

        return values


class ImageFilterParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=255)
    category_id: int | None = Field(default=None, ge=1)
    owner_id: int | None = Field(default=None, ge=1)
    processing_status: ProcessingStatus | None = None
    is_active: bool | None = None
    sort_by: ImageSortField = "created_at"
    sort_order: SortOrder = "desc"


class ImageListItemResponse(BaseModel):
    id: int
    filename: str
    file_url: str
    thumbnail_url: str | None
    file_size: int
    mime_type: str
    is_active: bool
    processing_status: str
    user_id: int
    created_at: datetime
    categories: list[str]


class PaginatedImageResponse(BaseModel):
    items: list[ImageListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ImageMetadataResponse(BaseModel):
    id: int
    filename: str
    file_path: str
    thumbnail_path: str | None
    file_url: str
    thumbnail_url: str | None
    file_size: int
    mime_type: str
    width: int | None
    height: int | None
    is_active: bool
    processing_status: str
    user_id: int
    created_at: datetime
    categories: list[str]


class BulkImageStatusRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)
    is_active: bool


class BulkImageDeleteRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)


class BulkImageCategoriesRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)
    category_ids: list[int] = Field(default_factory=list, max_length=50)


class BulkOperationResponse(BaseModel):
    message: str
    affected_count: int
    image_ids: list[int]



class ImageFilterParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=255)
    category_id: int | None = Field(default=None, ge=1)
    owner_id: int | None = Field(default=None, ge=1)
    processing_status: ProcessingStatus | None = None
    is_active: bool | None = None
    sort_by: ImageSortField = "created_at"
    sort_order: SortOrder = "desc"


class ImageListItemResponse(BaseModel):
    id: int
    filename: str
    file_url: str
    thumbnail_url: str | None
    file_size: int
    mime_type: str
    is_active: bool
    processing_status: str
    user_id: int
    created_at: datetime
    categories: list[str]


class PaginatedImageResponse(BaseModel):
    items: list[ImageListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ImageMetadataResponse(BaseModel):
    id: int
    filename: str
    file_path: str
    thumbnail_path: str | None
    file_url: str
    thumbnail_url: str | None
    file_size: int
    mime_type: str
    width: int | None
    height: int | None
    is_active: bool
    processing_status: str
    user_id: int
    created_at: datetime
    categories: list[str]


class BulkImageStatusRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)
    is_active: bool


class BulkImageDeleteRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)


class BulkImageCategoriesRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=100)
    category_ids: list[int] = Field(default_factory=list, max_length=50)


class BulkOperationResponse(BaseModel):
    message: str
    affected_count: int
    image_ids: list[int]