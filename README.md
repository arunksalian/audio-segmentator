# Audio Segmentation Service

A production-ready FastAPI microservice that splits audio files into segments based on SRT subtitle timestamps.

## Requirements

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) installed and on `PATH`

## Setup

**1. Create and activate a virtual environment**

```bash
# Create
python3 -m venv .venv

# Activate (macOS/Linux)
source .venv/bin/activate

# Activate (Windows)
.venv\Scripts\activate
```

**2. Install dependencies**

```bash
pip install -r requirements.txt
```

**3. Deactivate when done**

```bash
deactivate
```

## Run the service

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

API docs available at `http://localhost:8000/docs`

---

## API Reference

### `POST /split-audio`

Split an audio file into segments using an SRT file.

**Content-Type:** `multipart/form-data`

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `audio_file` | file | yes | — | Audio file (wav, mp3, m4a, flac, ogg, aac) |
| `srt_file` | file | yes | — | SRT subtitle file |
| `audio_format` | string | no | `wav` | Output segment format |
| `merge_short_segments` | bool | no | `false` | Merge segments shorter than `min_segment_length` |
| `min_segment_length` | float | no | `0.5` | Minimum segment duration in seconds |

**Example request:**

```bash
curl -X POST http://localhost:8000/split-audio \
  -F "audio_file=@audio.wav" \
  -F "srt_file=@subtitle.srt"
```

With optional parameters:

```bash
curl -X POST http://localhost:8000/split-audio \
  -F "audio_file=@audio.mp3" \
  -F "srt_file=@subtitle.srt" \
  -F "audio_format=mp3" \
  -F "merge_short_segments=true" \
  -F "min_segment_length=1.0"
```

**Example response:**

```json
{
  "status": "success",
  "request_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "segments": [
    {
      "index": 1,
      "start": "00:00:01.200",
      "end": "00:00:03.800",
      "text": "Hello, how are you?",
      "duration": 2.6,
      "file": "segment_001.wav"
    }
  ],
  "zip_download": "/download/3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "total_segments": 1,
  "skipped_segments": 0
}
```

---

### `GET /download/{request_id}`

Download the ZIP archive of all generated segments.

```bash
curl -O -J http://localhost:8000/download/3fa85f64-5717-4562-b3fc-2c963f66afa6
```

---

### `GET /health`

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

---

## Docker

**Build:**

```bash
docker build -t audio-segmentation-service .
```

**Run:**

```bash
docker run -p 8000:8000 audio-segmentation-service
```

**With volume mounts (persist output):**

```bash
docker run -p 8000:8000 \
  -v $(pwd)/output:/app/output \
  audio-segmentation-service
```

---

## SRT Format

The service supports standard SRT files:

```
1
00:00:01,200 --> 00:00:03,800
Hello, how are you?

2
00:00:05,000 --> 00:00:08,500
I am doing fine, thank you.
```

### Validation rules

- `start` must be less than `end`
- Duration must be greater than 0
- Segments must not overlap with the previous segment
- Invalid segments are skipped with a warning logged

---

## Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `MAX_WORKERS` | `4` | Thread pool size for parallel segment extraction |
| `MAX_UPLOAD_SIZE_MB` | `500` | Maximum upload size hint |

---

## Project structure

```
audio-segmentation-service/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, middleware, exception handlers
│   ├── routes.py        # API endpoint handlers
│   ├── models.py        # Pydantic request/response models
│   ├── srt_parser.py    # SRT parsing and validation
│   ├── audio_splitter.py# ffmpeg-based parallel audio splitting
│   ├── zip_service.py   # ZIP archive creation
│   ├── config.py        # Configuration constants
│   └── logger.py        # Structured logger factory
├── output/              # Generated segment files (per request_id)
├── temp/                # Temporary upload storage (auto-cleaned)
├── requirements.txt
├── Dockerfile
└── README.md
```
