import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"

TEMP_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_AUDIO_FORMATS = {"wav", "mp3", "m4a", "flac", "ogg", "aac"}
DEFAULT_AUDIO_FORMAT = "wav"
DEFAULT_MIN_SEGMENT_LENGTH = 0.5
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
