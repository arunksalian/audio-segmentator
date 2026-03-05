from pydantic import BaseModel, Field
from typing import List, Optional


class SubtitleEntry(BaseModel):
    index: int
    start: str
    end: str
    text: str
    start_seconds: float
    end_seconds: float
    duration: float


class SegmentResult(BaseModel):
    index: int
    start: str
    end: str
    text: str
    duration: float
    file: str


class SplitAudioResponse(BaseModel):
    status: str
    request_id: str
    segments: List[SegmentResult]
    zip_download: str
    total_segments: int
    skipped_segments: int


class HealthResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    detail: str
    request_id: Optional[str] = None
