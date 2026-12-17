
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Text,
    func,
    text,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from app.database.base import Base

from app.models.image_category import image_categories


class Image(Base):

    __tablename__ = "images"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Many images belong to one user
    user: Mapped["User"] = relationship(
        back_populates="images"
    )

    categories: Mapped[list["Category"]] = relationship(
        secondary=image_categories,
        back_populates="images"
    )

    thumbnail_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    file_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    width: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    height: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        server_default="pending",
        nullable=False
    )

    ai_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    ai_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    ai_tags: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True
    )

    ai_categories: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True
    )

    ai_status: Mapped[str] = mapped_column(
        String(30),
        default="not_processed",
        server_default=text("'not_processed'"),
        nullable=False
    )

    ai_error: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    ai_processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    ai_model: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

