import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.audio_splitter import split_audio
from app.config import (
    DEFAULT_AUDIO_FORMAT,
    DEFAULT_MIN_SEGMENT_LENGTH,
    OUTPUT_DIR,
    SUPPORTED_AUDIO_FORMATS,
    TEMP_DIR,
)
from app.logger import get_logger
from app.models import ErrorResponse, HealthResponse, SegmentResult, SplitAudioResponse
from app.srt_parser import parse_srt
from app.zip_service import create_zip

logger = get_logger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post(
    "/split-audio",
    response_model=SplitAudioResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def split_audio_endpoint(
    audio_file: UploadFile = File(..., description="Audio file (wav/mp3/m4a)"),
    srt_file: UploadFile = File(..., description="SRT subtitle file"),
    audio_format: Optional[str] = Form(DEFAULT_AUDIO_FORMAT),
    merge_short_segments: Optional[bool] = Form(False),
    min_segment_length: Optional[float] = Form(DEFAULT_MIN_SEGMENT_LENGTH),
) -> SplitAudioResponse:
    request_id = str(uuid.uuid4())
    started_at = time.perf_counter()

    logger.info(
        "[%s] Request received | audio=%s | srt=%s | format=%s | merge=%s | min_len=%.2f",
        request_id,
        audio_file.filename,
        srt_file.filename,
        audio_format,
        merge_short_segments,
        min_segment_length,
    )

    # Validate audio format
    fmt = (audio_format or DEFAULT_AUDIO_FORMAT).lower().strip()
    if fmt not in SUPPORTED_AUDIO_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format '{fmt}'. Supported: {sorted(SUPPORTED_AUDIO_FORMATS)}",
        )

    # Build per-request temp and output directories
    request_temp = TEMP_DIR / request_id
    request_output = OUTPUT_DIR / request_id
    request_temp.mkdir(parents=True, exist_ok=True)
    request_output.mkdir(parents=True, exist_ok=True)

    audio_ext = Path(audio_file.filename or "audio.wav").suffix or f".{fmt}"
    temp_audio_path = str(request_temp / f"audio{audio_ext}")
    temp_srt_path = str(request_temp / "subtitles.srt")

    try:
        # Save uploaded files to temp directory
        _save_upload(audio_file, temp_audio_path)
        _save_upload(srt_file, temp_srt_path)

        # Step 2-4: Parse and validate SRT
        entries, skipped = parse_srt(temp_srt_path, request_id)
        if not entries:
            raise HTTPException(
                status_code=400,
                detail="No valid subtitle segments found after validation.",
            )

        # Step 5-6: Split audio
        results, failed = split_audio(
            input_path=temp_audio_path,
            entries=entries,
            output_dir=str(request_output),
            audio_format=fmt,
            request_id=request_id,
            merge_short=merge_short_segments or False,
            min_segment_length=min_segment_length or DEFAULT_MIN_SEGMENT_LENGTH,
        )

        if not results:
            raise HTTPException(
                status_code=500,
                detail="All audio segments failed to extract. Check ffmpeg installation.",
            )

        if failed:
            logger.warning(
                "[%s] %d segment(s) failed extraction: %s",
                request_id, len(failed), failed,
            )

        # Step 7-8: Zip results
        zip_path = create_zip(str(request_output), request_id)

        elapsed = time.perf_counter() - started_at
        logger.info(
            "[%s] Completed in %.2f s | segments=%d | failed=%d | skipped=%d",
            request_id, elapsed, len(results), len(failed), skipped,
        )

        return SplitAudioResponse(
            status="success",
            request_id=request_id,
            segments=results,
            zip_download=f"/download/{request_id}",
            total_segments=len(results),
            skipped_segments=skipped + len(failed),
        )

    except HTTPException:
        raise
    except ValueError as exc:
        logger.error("[%s] Validation error: %s", request_id, exc)
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("[%s] Unexpected error: %s", request_id, exc)
        raise HTTPException(status_code=500, detail=f"Internal server error: {exc}")
    finally:
        # Clean up temp files; keep output for download
        if request_temp.exists():
            shutil.rmtree(request_temp, ignore_errors=True)


@router.get("/download/{request_id}")
async def download_zip(request_id: str) -> FileResponse:
    # Sanitise to prevent path traversal
    safe_id = Path(request_id).name
    zip_path = OUTPUT_DIR / safe_id / f"{safe_id}.zip"

    if not zip_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"No archive found for request_id '{safe_id}'. "
                   "It may have expired or never existed.",
        )

    logger.info("[%s] Serving zip download", safe_id)
    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=f"segments_{safe_id}.zip",
    )


# ── helpers ──────────────────────────────────────────────────────────────────

def _save_upload(upload: UploadFile, destination: str) -> None:
    """Stream an uploaded file to disk."""
    with open(destination, "wb") as f:
        shutil.copyfileobj(upload.file, f)
    logger.debug("Saved upload to %s", destination)
