from typing import List, Tuple
import pysrt

from app.models import SubtitleEntry
from app.logger import get_logger

logger = get_logger(__name__)


def _srt_time_to_seconds(t: pysrt.SubRipTime) -> float:
    return t.hours * 3600 + t.minutes * 60 + t.seconds + t.milliseconds / 1000.0


def _format_timestamp(t: pysrt.SubRipTime) -> str:
    return (
        f"{t.hours:02d}:{t.minutes:02d}:{t.seconds:02d}.{t.milliseconds:03d}"
    )


def parse_srt(file_path: str, request_id: str) -> Tuple[List[SubtitleEntry], int]:
    """
    Parse an SRT file and return validated subtitle entries.

    Returns:
        (valid_entries, skipped_count)
    """
    try:
        subs = pysrt.open(file_path, encoding="utf-8")
    except Exception as exc:
        logger.error("[%s] Failed to parse SRT file: %s", request_id, exc)
        raise ValueError(f"Invalid or unreadable SRT file: {exc}") from exc

    if len(subs) == 0:
        raise ValueError("SRT file contains no subtitle entries.")

    entries: List[SubtitleEntry] = []
    skipped = 0
    prev_end: float = -1.0

    for sub in subs:
        start_s = _srt_time_to_seconds(sub.start)
        end_s = _srt_time_to_seconds(sub.end)
        duration = round(end_s - start_s, 3)

        if start_s >= end_s:
            logger.warning(
                "[%s] Skipping segment %d: start (%.3f) >= end (%.3f)",
                request_id, sub.index, start_s, end_s,
            )
            skipped += 1
            continue

        if duration <= 0:
            logger.warning(
                "[%s] Skipping segment %d: zero or negative duration (%.3f s)",
                request_id, sub.index, duration,
            )
            skipped += 1
            continue

        if start_s < prev_end:
            logger.warning(
                "[%s] Skipping segment %d: overlaps with previous segment "
                "(start=%.3f, prev_end=%.3f)",
                request_id, sub.index, start_s, prev_end,
            )
            skipped += 1
            continue

        entry = SubtitleEntry(
            index=sub.index,
            start=_format_timestamp(sub.start),
            end=_format_timestamp(sub.end),
            text=sub.text.replace("\n", " ").strip(),
            start_seconds=start_s,
            end_seconds=end_s,
            duration=duration,
        )
        entries.append(entry)
        prev_end = end_s

        logger.info(
            "[%s] Parsed segment %d: %s --> %s (%.3f s)",
            request_id, sub.index, entry.start, entry.end, duration,
        )

    logger.info(
        "[%s] SRT parsing complete: %d valid, %d skipped",
        request_id, len(entries), skipped,
    )
    return entries, skipped
