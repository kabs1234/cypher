from collections.abc import Sequence

from catalog.models import Track

from .lrc import LyricLine

OPENING_MAX_LENGTH = 40


def seconds_for(track: Track, lines: Sequence[LyricLine], line_index: int) -> int:
    seconds = lines[line_index].seconds
    if seconds is not None:
        return int(seconds)
    return round(track.duration_seconds * line_index / len(lines))


def opening_of(text: str, limit: int = OPENING_MAX_LENGTH) -> str:
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    cut = stripped[: limit + 1].rsplit(" ", 1)[0].rstrip()
    return cut if 0 < len(cut) <= limit else stripped[:limit]


def find_fragment(line_text: str, fragment: str) -> int:
    return line_text.lower().find(fragment.lower()) if fragment else -1


def keep_non_overlapping(spans: Sequence[tuple[int, int]]) -> list[int]:
    kept: list[int] = []
    for index, (start, end) in enumerate(spans):
        if all(end <= spans[other][0] or start >= spans[other][1] for other in kept):
            kept.append(index)
    return kept
