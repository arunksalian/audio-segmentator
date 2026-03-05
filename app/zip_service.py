import os
import zipfile
from pathlib import Path

from app.logger import get_logger

logger = get_logger(__name__)


def create_zip(output_dir: str, request_id: str) -> str:
    """
    Zip all audio segment files in output_dir.

    Returns the absolute path to the created zip file.
    """
    output_path = Path(output_dir)
    zip_path = output_path / f"{request_id}.zip"

    segment_files = sorted(output_path.glob("segment_*.*"))
    if not segment_files:
        raise ValueError(f"No segment files found in {output_dir} to zip.")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in segment_files:
            zf.write(file_path, arcname=file_path.name)
            logger.info("[%s] Added %s to zip", request_id, file_path.name)

    logger.info(
        "[%s] Created zip archive: %s (%d files, %.2f KB)",
        request_id,
        zip_path,
        len(segment_files),
        zip_path.stat().st_size / 1024,
    )
    return str(zip_path)
