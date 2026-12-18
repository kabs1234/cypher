from dataclasses import replace

from django.test import TestCase

from annotations.importer import SINGLES_ALBUM_TITLE, import_lrclib_record
from annotations.lrclib import LrclibRecord
from annotations.models import Lyrics
from catalog.models import Album, Artist, Track

BASE_RECORD = LrclibRecord(
    id=1,
    track="Halo",
    artist="Beyoncé",
    album="",
    duration_seconds=261,
    plain="first line",
    synced="[00:01.00] first line",
    instrumental=False,
)


class ImportTests(TestCase):
    def test_albumless_song_goes_to_singles(self) -> None:
        track, created = import_lrclib_record(BASE_RECORD)

        self.assertTrue(created)
        self.assertEqual(track.album.title, SINGLES_ALBUM_TITLE)
        self.assertEqual(track.album.artist.name, "Beyoncé")
        self.assertIsNone(track.track_number)
        self.assertEqual(track.lrclib_id, 1)

    def test_import_stores_lyrics(self) -> None:
        track, _ = import_lrclib_record(BASE_RECORD)

        self.assertEqual(Lyrics.objects.get(track=track).synced_lrc, "[00:01.00] first line")

    def test_second_song_by_same_artist_reuses_artist_and_album(self) -> None:
        import_lrclib_record(BASE_RECORD)

        import_lrclib_record(replace(BASE_RECORD, id=2, track="Single Ladies"))

        self.assertEqual(Artist.objects.count(), 1)
        self.assertEqual(Album.objects.count(), 1)

    def test_reimport_returns_existing_track(self) -> None:
        first, _ = import_lrclib_record(BASE_RECORD)

        again, created = import_lrclib_record(BASE_RECORD)

        self.assertFalse(created)
        self.assertEqual(again.id, first.id)
        self.assertEqual(Track.objects.count(), 1)

    def test_punctuation_in_names_round_trips(self) -> None:
        record = replace(BASE_RECORD, id=3, track="N.Y. State of Mind", artist="Nas", album="Illmatic")

        track, _ = import_lrclib_record(record)

        self.assertEqual((track.title, track.album.title, track.album.artist.name), ("N.Y. State of Mind", "Illmatic", "Nas"))
