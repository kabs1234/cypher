from django.db import transaction

from catalog.models import Album, Artist, Track

from .lrclib import LrclibClient, LrclibRecord, TrackLookup
from .models import Lyrics

SINGLES_ALBUM_TITLE = "Singles"


@transaction.atomic
def import_lrclib_record(record: LrclibRecord) -> tuple[Track, bool]:
    existing = Track.objects.filter(lrclib_id=record.id).first()
    if existing is not None:
        return existing, False
    artist, _ = Artist.objects.get_or_create(name=record.artist)
    album, _ = Album.objects.get_or_create(artist=artist, title=record.album or SINGLES_ALBUM_TITLE)
    track = Track.objects.create(
        title=record.track,
        album=album,
        duration_seconds=record.duration_seconds,
        lrclib_id=record.id,
    )
    store_lyrics(track, record)
    return track, True


def ensure_lyrics(track: Track, client: LrclibClient) -> Lyrics | None:
    existing = Lyrics.objects.filter(track=track).first()
    if existing is not None:
        return existing
    record = fetch_record_for(track, client)
    return None if record is None else store_lyrics(track, record)


def fetch_record_for(track: Track, client: LrclibClient) -> LrclibRecord | None:
    if track.lrclib_id is not None:
        return client.get(track.lrclib_id)
    lookup = TrackLookup(
        artist=track.album.artist.name,
        track=track.title,
        album=track.album.title,
        duration_seconds=track.duration_seconds,
    )
    return client.find(lookup)


def store_lyrics(track: Track, record: LrclibRecord) -> Lyrics:
    return Lyrics.objects.create(
        track=track,
        synced_lrc=record.synced,
        plain_text=record.plain,
        is_instrumental=record.instrumental,
    )
