
from pathlib import Path

from PIL import Image as PILImage, ImageOps

from starlette.concurrency import run_in_threadpool
from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from app.models.image import Image as ImageModel


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

THUMBNAIL_DIR = STATIC_DIR / "images" / "thumbnails"


def generate_thumbnail(original_path: str, thumbnail_path: str):

    with PILImage.open(original_path) as image:

        image = ImageOps.exif_transpose(image)

        image.thumbnail((300, 300))

        image.save(
            thumbnail_path,
            format="WEBP",
            quality=85
        )

        return image.width, image.height


async def process_image_background(
    image_id: int,
    original_path: str
):

    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(ImageModel).where(
                ImageModel.id == image_id
            )
        )

        image = result.scalar_one_or_none()

        if image is None:
            return

        image.processing_status = "processing"
        await db.commit()

        try:

            THUMBNAIL_DIR.mkdir(
                parents=True,
                exist_ok=True
            )

            thumbnail_filename = f"{image_id}_thumb.webp"

            thumbnail_path = (
                THUMBNAIL_DIR / thumbnail_filename
            )

            width, height = await run_in_threadpool(
                generate_thumbnail,
                original_path,
                str(thumbnail_path)
            )

            image.thumbnail_path = (
                f"images/thumbnails/{thumbnail_filename}"
            )

            # image.width = width
            # image.height = height
            image.processing_status = "completed"

            await db.commit()

        except Exception:

            await db.rollback()

            result = await db.execute(
                select(ImageModel).where(
                    ImageModel.id == image_id
                )
            )

            image = result.scalar_one_or_none()

            if image is not None:
                image.processing_status = "failed"
                await db.commit()

            raise
