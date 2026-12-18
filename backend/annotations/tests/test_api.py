from dataclasses import dataclass, field, replace
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from annotations.lrclib import LrclibRecord, LrclibUnavailable
from annotations.models import Lyrics, Passage, Phrase, PhraseOrigin
from catalog.models import Album, AnnotationStatus, Artist, Track
from library.models import Collection, CollectionItem, UnclearMark

RECORD = LrclibRecord(
    id=7,
    track="DNA.",
    artist="Kendrick Lamar",
    album="DAMN.",
    duration_seconds=185,
    plain="first line\nsecond line",
    synced="[00:01.00] first line\n[00:05.00] second line",
    instrumental=False,
)


@dataclass
class FakeLrclib:
    record: LrclibRecord | None = RECORD
    unavailable: bool = False
    calls: list = field(default_factory=list)

    def answer(self, name: str) -> LrclibRecord | None:
        self.calls.append(name)
        if self.unavailable:
            raise LrclibUnavailable("down")
        return self.record

    def get(self, lrclib_id: int) -> LrclibRecord | None:
        return self.answer("get")

    def find(self, lookup: object) -> LrclibRecord | None:
        return self.answer("find")

    def search(self, query: str) -> list[LrclibRecord]:
        found = self.answer("search")
        return [] if found is None else [found]



@override_settings(GEMINI_API_KEY="test-key")
class AnnotationApiTests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.user = User.objects.create_user("ann", password="pw-123456!")
        self.staff = User.objects.create_user("editor", password="pw-123456!", is_staff=True)
        artist = Artist.objects.create(name="Kendrick Lamar")
        album = Album.objects.create(title="DAMN.", artist=artist)
        self.track = Track.objects.create(title="DNA.", album=album, duration_seconds=185, lrclib_id=7)
        self.fake = FakeLrclib()
        patcher = patch("annotations.views.get_lrclib_client", return_value=self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def give_lyrics(self, synced: str = RECORD.synced, instrumental: bool = False) -> None:
        Lyrics.objects.create(track=self.track, synced_lrc=synced, is_instrumental=instrumental)

    def generate(self, payload: dict | None = None):
        return self.client.post(f"/api/tracks/{self.track.id}/generate/", payload or {}, format="json")

    def test_guest_cannot_search_import_or_generate(self) -> None:
        search = self.client.get("/api/lrclib/search/?q=dna")
        imported = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")
        generated = self.generate()

        self.assertEqual(
            [search.status_code, imported.status_code, generated.status_code],
            [status.HTTP_401_UNAUTHORIZED] * 3,
        )

    def test_guest_can_read_lyrics_and_they_are_stored_once(self) -> None:
        first = self.client.get(f"/api/tracks/{self.track.id}/lyrics/")
        self.client.get(f"/api/tracks/{self.track.id}/lyrics/")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual([line["text"] for line in first.data["lines"]], ["first line", "second line"])
        self.assertTrue(first.data["has_synced"])
        self.assertEqual(self.fake.calls, ["get"])

    def test_lyrics_service_down_is_502(self) -> None:
        self.fake.unavailable = True

        response = self.client.get(f"/api/tracks/{self.track.id}/lyrics/")

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)

    def test_lyrics_not_found_is_404(self) -> None:
        self.fake.record = None

        response = self.client.get(f"/api/tracks/{self.track.id}/lyrics/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_search_requires_query(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.get("/api/lrclib/search/")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_search_marks_already_imported_tracks(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.get("/api/lrclib/search/?q=dna")

        self.assertEqual(response.data[0]["already_imported_track_id"], self.track.id)
        self.assertEqual(response.data[0]["lrclib_id"], 7)

    def test_search_merges_uploads_of_the_same_song(self) -> None:
        self.fake.search = lambda query: [
            RECORD,
            replace(RECORD, id=8, album="Kendrick Lamar Videos"),
            replace(RECORD, id=9, track="Dna"),
            replace(RECORD, id=10, track="DNA. (Remix)", artist="Someone Else"),
        ]
        self.client.force_authenticate(self.staff)

        response = self.client.get("/api/lrclib/search/?q=dna")

        self.assertEqual([item["lrclib_id"] for item in response.data], [7, 10])

    def test_search_recognises_a_track_already_in_cypher_by_name(self) -> None:
        Track.objects.filter(pk=self.track.pk).update(lrclib_id=None)
        self.fake.search = lambda query: [replace(RECORD, id=555)]
        self.client.force_authenticate(self.staff)

        response = self.client.get("/api/lrclib/search/?q=dna")

        self.assertEqual(response.data[0]["already_imported_track_id"], self.track.id)

    def test_import_twice_returns_created_then_existing(self) -> None:
        self.track.delete()
        self.client.force_authenticate(self.staff)

        first = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")
        second = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")

        self.assertEqual((first.status_code, second.status_code), (status.HTTP_201_CREATED, status.HTTP_200_OK))
        self.assertEqual(first.data["id"], second.data["id"])

    def test_import_unknown_id_is_404(self) -> None:
        self.fake.record = None
        self.client.force_authenticate(self.staff)

        response = self.client.post("/api/tracks/import/", {"lrclib_id": 999}, format="json")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_generate_queues_job(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.staff)

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(response.data["status"], "queued")
        self.track.refresh_from_db()
        self.assertEqual(response.data["step"], "full")
        self.assertEqual(
            (self.track.translation_status, self.track.breakdown_status), (AnnotationStatus.QUEUED, AnnotationStatus.QUEUED)
        )

    def test_second_generate_while_queued_is_409(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.staff)
        self.generate()

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_reader_gets_403_on_generate(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.user)

        self.assertEqual(self.generate().status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_gets_403_on_import(self) -> None:
        self.client.force_authenticate(self.user)

        response = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_gets_403_on_lrclib_search(self) -> None:
        self.client.force_authenticate(self.user)

        self.assertEqual(self.client.get("/api/lrclib/search/?q=dna").status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_regenerate_done_track(self) -> None:
        self.give_lyrics()
        Track.objects.filter(pk=self.track.pk).update(breakdown_status=AnnotationStatus.DONE)
        self.client.force_authenticate(self.staff)

        self.assertEqual(self.generate().status_code, status.HTTP_202_ACCEPTED)

    def test_staff_generate_accepts_step(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.staff)

        response = self.generate({"step": "translation"})

        self.track.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(response.data["step"], "translation")
        self.assertEqual(
            (self.track.translation_status, self.track.breakdown_status), (AnnotationStatus.QUEUED, AnnotationStatus.NONE)
        )

    def test_generate_rejects_unknown_step(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.staff)

        self.assertEqual(self.generate({"step": "everything"}).status_code, status.HTTP_400_BAD_REQUEST)

    def test_regeneration_impact_counts(self) -> None:
        phrase = Phrase.objects.create(
            track=self.track, line_index=0, seconds=1, original="first", note="первая", origin=PhraseOrigin.TRANSLATION
        )
        passage = Passage.objects.create(track=self.track, first_line=0, last_line=1, seconds=1, first_line_text="first", meaning="…")
        CollectionItem.objects.create(collection=Collection.objects.get(owner=self.user), phrase=phrase)
        UnclearMark.objects.create(user=self.user, passage=passage)
        self.client.force_authenticate(self.staff)

        counts = {
            step: self.client.get(f"/api/tracks/{self.track.id}/regeneration-impact/?step={step}").data
            for step in ["translation", "breakdown", "full"]
        }

        self.assertEqual(counts["translation"], {"saved_phrases": 1, "unclear_marks": 0})
        self.assertEqual(counts["breakdown"], {"saved_phrases": 0, "unclear_marks": 1})
        self.assertEqual(counts["full"], {"saved_phrases": 1, "unclear_marks": 1})

    def test_reader_gets_403_on_regeneration_impact(self) -> None:
        self.client.force_authenticate(self.user)

        response = self.client.get(f"/api/tracks/{self.track.id}/regeneration-impact/?step=full")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_generate_without_key_is_503(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.staff)

        with override_settings(GEMINI_API_KEY=""):
            response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_generate_instrumental_is_422(self) -> None:
        self.give_lyrics(synced="", instrumental=True)
        self.client.force_authenticate(self.staff)

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)
