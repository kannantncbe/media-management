
from sqlalchemy import Table, Column, ForeignKey, Integer

from app.database.base import Base


image_categories = Table(
    "image_categories",
    Base.metadata,

    Column(
        "image_id",
        Integer,
        ForeignKey("images.id", ondelete="CASCADE"),
        primary_key=True
    ),

    Column(
        "category_id",
        Integer,
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True
    )
)
