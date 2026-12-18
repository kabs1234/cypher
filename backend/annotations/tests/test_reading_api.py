from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from annotations.models import LineTranslation, Lyrics, Passage, Phrase, PhraseOrigin
from catalog.models import Album, Artist, Term, TermType, Track
from library.models import UnclearMark

SYNCED = (
    "[00:03.00] The renegade, you been afraid I penetrate pop culture\n"
    "[00:08.00] Bring 'em a lot closer to the block where they pop toasters\n"
    "[00:13.00] And they live with they moms, got dropped roadsters\n"
    "[00:18.00] From a block where they push rocks"
)


class ReadingApiTests(APITestCase):
    def setUp(self) -> None:
        self.reader = User.objects.create_user("ann", password="pw-123456!")
        self.other_reader = User.objects.create_user("bob", password="pw-123456!")
        self.staff = User.objects.create_user("editor", password="pw-123456!", is_staff=True)
        artist = Artist.objects.create(name="Jay-Z")
        album = Album.objects.create(title="The Blueprint", artist=artist)
        self.track = Track.objects.create(title="Renegade", album=album, duration_seconds=337)
        self.passage = self.make_passage(first_line=0, last_line=1)
        self.term = Term.objects.create(name="Marcy", type=TermType.PLACE, explanation="Projects.", sources="x")
        self.phrase = Phrase.objects.create(
            track=self.track, line_index=1, seconds=8, original="pop toasters", translated="палят из пушек",
            note="toaster — сленг: пушка", origin=PhraseOrigin.TRANSLATION,
        )

    def make_passage(self, first_line: int, last_line: int) -> Passage:
        return Passage.objects.create(
            track=self.track, first_line=first_line, last_line=last_line, seconds=first_line * 5,
            first_line_text="opening", wordplay="«pop culture» → «pop toasters»", meaning="Смысл.",
        )

    def passage_url(self, passage: Passage | None = None) -> str:
        return f"/api/passages/{(passage or self.passage).id}/"

    def get_passage(self) -> dict:
        return self.client.get(self.passage_url()).data

    def test_anonymous_reads_passages_with_null_count(self) -> None:
        response = self.client.get(f"/api/passages/?track={self.track.id}")

        passage = response.data["results"][0]
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIs(passage["is_unclear"], False)
        self.assertIsNone(passage["unclear_count"])
        self.assertEqual(passage["wordplay"], "«pop culture» → «pop toasters»")

    def test_staff_sees_unclear_count(self) -> None:
        UnclearMark.objects.create(user=self.reader, passage=self.passage)
        UnclearMark.objects.create(user=self.other_reader, passage=self.passage)
        self.client.force_authenticate(self.staff)

        self.assertEqual(self.get_passage()["unclear_count"], 2)

    def test_reader_toggles_unclear(self) -> None:
        self.client.force_authenticate(self.reader)

        first = self.client.put(f"{self.passage_url()}unclear/")
        self.client.put(f"{self.passage_url()}unclear/")
        marked = self.get_passage()
        removed = self.client.delete(f"{self.passage_url()}unclear/")

        self.assertEqual((first.status_code, removed.status_code), (status.HTTP_204_NO_CONTENT,) * 2)
        self.assertIs(marked["is_unclear"], True)
        self.assertIsNone(marked["unclear_count"])
        self.assertFalse(UnclearMark.objects.exists())
        self.assertIs(self.get_passage()["is_unclear"], False)

    def test_unclear_mark_is_private_to_its_reader(self) -> None:
        UnclearMark.objects.create(user=self.other_reader, passage=self.passage)
        self.client.force_authenticate(self.reader)

        self.assertIs(self.get_passage()["is_unclear"], False)

    def test_anonymous_cannot_mark_unclear(self) -> None:
        response = self.client.put(f"{self.passage_url()}unclear/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_reader_gets_403_on_passage_patch(self) -> None:
        self.client.force_authenticate(self.reader)

        response = self.client.patch(self.passage_url(), {"meaning": "Другое."}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_gets_403_on_phrase_delete(self) -> None:
        self.client.force_authenticate(self.reader)

        response = self.client.delete(f"/api/phrases/{self.phrase.id}/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_nobody_creates_passages_through_the_api(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.post("/api/passages/", {"track": self.track.id}, format="json")

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_staff_patch_passage_clears_marks(self) -> None:
        UnclearMark.objects.create(user=self.reader, passage=self.passage)
        self.client.force_authenticate(self.staff)

        response = self.client.patch(self.passage_url(), {"meaning": "Яснее."}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["meaning"], "Яснее.")
        self.assertFalse(UnclearMark.objects.exists())

    def test_staff_patch_passage_range_recomputes_seconds_and_opening(self) -> None:
        Lyrics.objects.create(track=self.track, synced_lrc=SYNCED)
        self.client.force_authenticate(self.staff)

        response = self.client.patch(self.passage_url(), {"first_line": 1, "last_line": 2}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["seconds"], 8)
        self.assertEqual(response.data["first_line_text"], "Bring 'em a lot closer to the block")

    def test_patch_passage_rejects_overlap(self) -> None:
        self.make_passage(first_line=3, last_line=3)
        self.client.force_authenticate(self.staff)

        response = self.client.patch(self.passage_url(), {"last_line": 3}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_passage_rejects_reversed_range(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.patch(self.passage_url(), {"first_line": 2}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_phrase_includes_term_detail(self) -> None:
        Phrase.objects.filter(pk=self.phrase.pk).update(term=self.term)

        response = self.client.get(f"/api/phrases/?track={self.track.id}")

        phrase = response.data["results"][0]
        self.assertEqual(phrase["term_detail"]["name"], "Marcy")
        self.assertEqual(phrase["track_title"], "Renegade")
        self.assertEqual((phrase["origin"], phrase["translated"]), ("translation", "палят из пушек"))

    def test_staff_patch_phrase_note(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.patch(f"/api/phrases/{self.phrase.id}/", {"note": "пушка"}, format="json")

        self.assertEqual(response.data["note"], "пушка")

    def test_patch_phrase_cannot_leave_it_empty(self) -> None:
        self.client.force_authenticate(self.staff)

        response = self.client.patch(f"/api/phrases/{self.phrase.id}/", {"note": ""}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_line_translations_listed_in_line_order(self) -> None:
        LineTranslation.objects.create(track=self.track, line_index=1, text="Вторая")
        LineTranslation.objects.create(track=self.track, line_index=0, text="Первая")

        response = self.client.get(f"/api/line-translations/?track={self.track.id}")

        self.assertEqual([line["text"] for line in response.data["results"]], ["Первая", "Вторая"])

    def test_needs_review_orders_by_count_staff_only(self) -> None:
        busier = self.make_passage(first_line=3, last_line=3)
        UnclearMark.objects.create(user=self.reader, passage=self.passage)
        UnclearMark.objects.create(user=self.reader, passage=busier)
        UnclearMark.objects.create(user=self.other_reader, passage=busier)
        self.make_passage(first_line=2, last_line=2)

        self.client.force_authenticate(self.reader)
        forbidden = self.client.get("/api/passages/needs-review/")
        self.client.force_authenticate(self.staff)
        response = self.client.get("/api/passages/needs-review/")

        rows = response.data["results"]
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual([(row["id"], row["unclear_count"]) for row in rows], [(busier.id, 2), (self.passage.id, 1)])
        self.assertEqual((rows[0]["track_title"], rows[0]["album_title"]), ("Renegade", "The Blueprint"))
