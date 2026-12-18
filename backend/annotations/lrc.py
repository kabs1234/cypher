import re
from typing import NamedTuple

TIMESTAMP_TAG = re.compile(r"\[(\d+):(\d{2}(?:\.\d+)?)\]")
SECONDS_PER_MINUTE = 60


class LyricLine(NamedTuple):
    index: int
    seconds: float | None
    text: str


def parse_lrc(lrc: str) -> list[LyricLine]:
    timed = sorted(
        (moment, text) for raw_line in lrc.splitlines() for moment, text in timed_entries(raw_line)
    )
    return [LyricLine(index, moment, text) for index, (moment, text) in enumerate(timed)]


def timed_entries(raw_line: str) -> list[tuple[float, str]]:
    moments = []
    rest = raw_line.strip()
    while match := TIMESTAMP_TAG.match(rest):
        minutes, seconds = match.groups()
        moments.append(int(minutes) * SECONDS_PER_MINUTE + float(seconds))
        rest = rest[match.end():]
    text = rest.strip()
    return [(moment, text) for moment in moments] if text else []


def lines_for(synced_lrc: str, plain_text: str) -> list[LyricLine]:
    return parse_lrc(synced_lrc) or plain_lines(plain_text)


def plain_lines(text: str) -> list[LyricLine]:
    stripped = (line.strip() for line in text.splitlines())
    return [LyricLine(index, None, line) for index, line in enumerate(line for line in stripped if line)]
