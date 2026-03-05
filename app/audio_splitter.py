import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Tuple

import ffmpeg

from app.config import MAX_WORKERS
from app.logger import get_logger
from app.models import SubtitleEntry, SegmentResult

logger = get_logger(__name__)


def _build_segment_filename(index: int, audio_format: str) -> str:
    return f"segment_{index:03d}.{audio_format}"


def _split_single_segment(
    input_path: str,
    output_path: str,
    start: float,
    end: float,
    audio_format: str,
    request_id: str,
    segment_index: int,
) -> None:
    """Extract a single audio segment using ffmpeg."""
    duration = end - start
    try:
        stream = ffmpeg.input(input_path, ss=start, t=duration)

        if audio_format == "wav":
            stream = ffmpeg.output(stream, output_path, acodec="copy")
        elif audio_format == "mp3":
            stream = ffmpeg.output(stream, output_path, acodec="libmp3lame", audio_bitrate="192k")
        elif audio_format == "m4a":
            stream = ffmpeg.output(stream, output_path, acodec="aac", audio_bitrate="192k")
        else:
            stream = ffmpeg.output(stream, output_path, acodec="copy")

        ffmpeg.run(
            stream,
            overwrite_output=True,
            quiet=True,
            capture_stdout=True,
            capture_stderr=True,
        )
        logger.info(
            "[%s] Extracted segment %d: %.3f --> %.3f to %s",
            request_id, segment_index, start, end, output_path,
        )
    except ffmpeg.Error as exc:
        stderr = exc.stderr.decode(errors="replace") if exc.stderr else ""
        logger.error(
            "[%s] ffmpeg failed for segment %d: %s",
            request_id, segment_index, stderr,
        )
        raise RuntimeError(
            f"ffmpeg error on segment {segment_index}: {stderr}"
        ) from exc


def _merge_short_segments(
    entries: List[SubtitleEntry],
    min_length: float,
    request_id: str,
) -> List[SubtitleEntry]:
    """Merge segments shorter than min_length into the previous segment."""
    if not entries:
        return entries

    merged: List[SubtitleEntry] = []
    for entry in entries:
        if entry.duration < min_length and merged:
            prev = merged[-1]
            new_end_s = entry.end_seconds
            new_duration = round(new_end_s - prev.start_seconds, 3)
            logger.warning(
                "[%s] Merging short segment %d (%.3f s) into segment %d",
                request_id, entry.index, entry.duration, prev.index,
            )
            merged[-1] = SubtitleEntry(
                index=prev.index,
                start=prev.start,
                end=entry.end,
                text=f"{prev.text} {entry.text}".strip(),
                start_seconds=prev.start_seconds,
                end_seconds=new_end_s,
                duration=new_duration,
            )
        else:
            merged.append(entry)

    return merged


def split_audio(
    input_path: str,
    entries: List[SubtitleEntry],
    output_dir: str,
    audio_format: str,
    request_id: str,
    merge_short: bool = False,
    min_segment_length: float = 0.5,
) -> Tuple[List[SegmentResult], List[int]]:
    """
    Split audio file into segments based on subtitle entries.

    Returns:
        (results, failed_indices)
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    if merge_short:
        entries = _merge_short_segments(entries, min_segment_length, request_id)

    tasks: List[Tuple[SubtitleEntry, str]] = []
    for i, entry in enumerate(entries, start=1):
        filename = _build_segment_filename(i, audio_format)
        output_path = os.path.join(output_dir, filename)
        tasks.append((entry, output_path))

    results: List[SegmentResult] = []
    failed_indices: List[int] = []
    futures = {}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        for i, (entry, output_path) in enumerate(tasks, start=1):
            future = executor.submit(
                _split_single_segment,
                input_path,
                output_path,
                entry.start_seconds,
                entry.end_seconds,
                audio_format,
                request_id,
                entry.index,
            )
            futures[future] = (i, entry, output_path)

        for future in as_completed(futures):
            seq_index, entry, output_path = futures[future]
            filename = os.path.basename(output_path)
            try:
                future.result()
                results.append(
                    SegmentResult(
                        index=entry.index,
                        start=entry.start,
                        end=entry.end,
                        text=entry.text,
                        duration=entry.duration,
                        file=filename,
                    )
                )
            except RuntimeError as exc:
                logger.error(
                    "[%s] Segment %d failed: %s", request_id, entry.index, exc
                )
                failed_indices.append(entry.index)

    # Sort results by original subtitle index for deterministic ordering
    results.sort(key=lambda r: r.index)
    return results, failed_indices
