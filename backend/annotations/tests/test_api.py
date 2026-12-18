from dataclasses import dataclass, field, replace
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from annotations.lrclib import LrclibRecord, LrclibUnavailable
from annotations.models import Lyrics
from catalog.models import Album, AnnotationStatus, Artist, Track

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
LOW_RATES = {"ai": "2/day"}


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


def throttle_rates(rates: dict) -> dict:
    return {
        "DEFAULT_THROTTLE_RATES": rates,
        "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.TokenAuthentication"],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
        "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
        "EXCEPTION_HANDLER": "config.exceptions.error_shape_handler",
    }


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

    def generate(self):
        return self.client.post(f"/api/tracks/{self.track.id}/generate/")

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
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/lrclib/search/")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_search_marks_already_imported_tracks(self) -> None:
        self.client.force_authenticate(self.user)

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
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/lrclib/search/?q=dna")

        self.assertEqual([item["lrclib_id"] for item in response.data], [7, 10])

    def test_search_recognises_a_track_already_in_cypher_by_name(self) -> None:
        Track.objects.filter(pk=self.track.pk).update(lrclib_id=None)
        self.fake.search = lambda query: [replace(RECORD, id=555)]
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/lrclib/search/?q=dna")

        self.assertEqual(response.data[0]["already_imported_track_id"], self.track.id)

    def test_import_twice_returns_created_then_existing(self) -> None:
        self.track.delete()
        self.client.force_authenticate(self.user)

        first = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")
        second = self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json")

        self.assertEqual((first.status_code, second.status_code), (status.HTTP_201_CREATED, status.HTTP_200_OK))
        self.assertEqual(first.data["id"], second.data["id"])

    def test_import_unknown_id_is_404(self) -> None:
        self.fake.record = None
        self.client.force_authenticate(self.user)

        response = self.client.post("/api/tracks/import/", {"lrclib_id": 999}, format="json")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_generate_queues_job(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.user)

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(response.data["status"], "queued")
        self.track.refresh_from_db()
        self.assertEqual(self.track.annotation_status, AnnotationStatus.QUEUED)

    def test_second_generate_while_queued_is_409(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.user)
        self.generate()

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_done_track_only_staff_can_regenerate(self) -> None:
        self.give_lyrics()
        Track.objects.filter(pk=self.track.pk).update(annotation_status=AnnotationStatus.DONE)

        self.client.force_authenticate(self.user)
        by_user = self.generate()
        self.client.force_authenticate(self.staff)
        by_staff = self.generate()

        self.assertEqual((by_user.status_code, by_staff.status_code), (status.HTTP_409_CONFLICT, status.HTTP_202_ACCEPTED))

    def test_generate_without_key_is_503(self) -> None:
        self.give_lyrics()
        self.client.force_authenticate(self.user)

        with override_settings(GEMINI_API_KEY=""):
            response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_generate_instrumental_is_422(self) -> None:
        self.give_lyrics(synced="", instrumental=True)
        self.client.force_authenticate(self.user)

        response = self.generate()

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

    @override_settings(REST_FRAMEWORK=throttle_rates(LOW_RATES))
    def test_import_is_throttled_for_users_not_staff(self) -> None:
        self.client.force_authenticate(self.user)
        user_codes = [self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json").status_code for _ in range(3)]
        self.client.force_authenticate(self.staff)
        staff_codes = [self.client.post("/api/tracks/import/", {"lrclib_id": 7}, format="json").status_code for _ in range(3)]

        self.assertEqual(user_codes[-1], status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertNotIn(status.HTTP_429_TOO_MANY_REQUESTS, staff_codes)
