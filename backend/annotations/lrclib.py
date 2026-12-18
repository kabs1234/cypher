import re
from dataclasses import dataclass
from typing import Protocol

import requests

BASE_URL = "https://lrclib.net/api"
USER_AGENT = "Cypher/1.0 (study project)"
TIMEOUT_SECONDS = 10
MAX_SEARCH_RESULTS = 20
HTTP_NOT_FOUND = 404
HTTP_SERVER_ERROR = 500
LEADING_TRACK_NUMBER = re.compile(r"^\d{1,2}\s*[-.)]\s+")


class LrclibUnavailable(Exception):
    pass


class HttpSession(Protocol):
    def get(self, url: str, **kwargs: object) -> requests.Response: ...


@dataclass(frozen=True)
class LrclibRecord:
    id: int
    track: str
    artist: str
    album: str
    duration_seconds: int
    plain: str
    synced: str
    instrumental: bool


@dataclass(frozen=True)
class TrackLookup:
    artist: str
    track: str
    album: str
    duration_seconds: int


class LrclibClient:
    def __init__(self, session: HttpSession | None = None) -> None:
        self.session = session or requests.Session()

    def search(self, query: str) -> list[LrclibRecord]:
        payload = self.fetch("/search", {"q": query})
        return [to_record(item) for item in (payload or [])[:MAX_SEARCH_RESULTS]]

    def get(self, lrclib_id: int) -> LrclibRecord | None:
        payload = self.fetch(f"/get/{lrclib_id}")
        return None if payload is None else to_record(payload)

    def find(self, lookup: TrackLookup) -> LrclibRecord | None:
        params = {
            "artist_name": lookup.artist,
            "track_name": lookup.track,
            "album_name": lookup.album,
            "duration": lookup.duration_seconds,
        }
        payload = self.fetch("/get", params)
        return None if payload is None else to_record(payload)

    def fetch(self, path: str, params: dict | None = None) -> object | None:
        try:
            response = self.session.get(
                f"{BASE_URL}{path}",
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT_SECONDS,
            )
        except requests.RequestException as error:
            raise LrclibUnavailable(str(error)) from error
        if response.status_code == HTTP_NOT_FOUND:
            return None
        if response.status_code >= HTTP_SERVER_ERROR:
            raise LrclibUnavailable(f"LRCLIB answered {response.status_code}")
        return response.json()


def to_record(item: dict) -> LrclibRecord:
    artist = item["artistName"].strip()
    return LrclibRecord(
        id=item["id"],
        track=tidy_track_title(item["trackName"], artist),
        artist=artist,
        album=strip_artist_prefix(item.get("albumName") or "", artist),
        duration_seconds=round(item.get("duration") or 0),
        plain=item.get("plainLyrics") or "",
        synced=item.get("syncedLyrics") or "",
        instrumental=bool(item.get("instrumental")),
    )


def tidy_track_title(title: str, artist: str) -> str:
    return strip_artist_prefix(LEADING_TRACK_NUMBER.sub("", title.strip()), artist)


def strip_artist_prefix(name: str, artist: str) -> str:
    prefix = re.compile(rf"^{re.escape(artist)}\s*[-–—]\s*", re.IGNORECASE)
    return prefix.sub("", name.strip()) if artist else name.strip()


def get_lrclib_client() -> LrclibClient:
    return LrclibClient()
