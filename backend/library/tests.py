from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from annotations.lrc import LyricLine
from annotations.models import Passage, Phrase, PhraseOrigin
from annotations.translation import TranslationResult, save_translation
from catalog.models import Album, Artist, Term, TermType, Track

from .models import Collection, CollectionItem, UnclearMark
from .serializers import DUPLICATE_MESSAGE, ONE_TARGET_MESSAGE


class CollectionApiTests(APITestCase):
    def setUp(self) -> None:
        self.owner = User.objects.create_user("ann", password="pw-123456!")
        self.stranger = User.objects.create_user("bob", password="pw-123456!")
        artist = Artist.objects.create(name="Kendrick Lamar")
        album = Album.objects.create(title="DAMN.", artist=artist)
        self.track = Track.objects.create(title="DNA.", album=album, track_number=2, duration_seconds=185)
        self.term = Term.objects.create(name="Compton", type=TermType.PLACE, explanation="A city.", sources="x")
        self.favorites = Collection.objects.get(owner=self.owner, is_default=True)
        self.client.force_authenticate(self.owner)

    def add_item(self, collection_id: int, payload: dict):
        return self.client.post(f"/api/collections/{collection_id}/items/", payload, format="json")

    def test_new_user_gets_one_favorites_collection(self) -> None:
        collections = Collection.objects.filter(owner=self.owner)

        self.assertEqual([(item.name, item.is_default) for item in collections], [("Favorites", True)])

    def test_guest_cannot_list_collections(self) -> None:
        self.client.force_authenticate(None)

        response = self.client.get("/api/collections/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_other_users_collection_is_not_found(self) -> None:
        self.client.force_authenticate(self.stranger)

        detail = self.client.get(f"/api/collections/{self.favorites.id}/")
        add = self.add_item(self.favorites.id, {"track": self.track.id})

        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(add.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_rename_and_delete_collection(self) -> None:
        created = self.client.post("/api/collections/", {"name": "Deep cuts"}, format="json")
        collection_url = f"/api/collections/{created.data['id']}/"

        renamed = self.client.patch(collection_url, {"name": "Deeper cuts"}, format="json")
        deleted = self.client.delete(collection_url)

        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(renamed.data["name"], "Deeper cuts")
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_default_collection_cannot_be_deleted(self) -> None:
        response = self.client.delete(f"/api/collections/{self.favorites.id}/")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_add_track_and_term_and_count_them(self) -> None:
        self.add_item(self.favorites.id, {"track": self.track.id})
        self.add_item(self.favorites.id, {"term": self.term.id})

        response = self.client.get(f"/api/collections/{self.favorites.id}/")
        items = self.client.get(f"/api/collections/{self.favorites.id}/items/?kind=term")

        self.assertEqual(response.data["item_count"], 2)
        self.assertEqual([item["term_detail"]["name"] for item in items.data["results"]], ["Compton"])

    def test_duplicate_item_is_rejected(self) -> None:
        self.add_item(self.favorites.id, {"track": self.track.id})

        response = self.add_item(self.favorites.id, {"track": self.track.id})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_item_needs_exactly_one_target(self) -> None:
        both = self.add_item(self.favorites.id, {"track": self.track.id, "term": self.term.id})
        neither = self.add_item(self.favorites.id, {})

        self.assertEqual(both.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(neither.status_code, status.HTTP_400_BAD_REQUEST)

    def test_saved_lists_collections_containing_term(self) -> None:
        item = self.add_item(self.favorites.id, {"term": self.term.id})

        response = self.client.get(f"/api/saved/?term={self.term.id}")

        self.assertEqual(response.data, [{"collection": self.favorites.id, "item": item.data["id"]}])

    def test_remove_item(self) -> None:
        item = self.add_item(self.favorites.id, {"track": self.track.id})

        response = self.client.delete(f"/api/collections/{self.favorites.id}/items/{item.data['id']}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(self.favorites.items.exists())

    def test_deleting_user_deletes_collections(self) -> None:
        self.owner.delete()

        self.assertFalse(Collection.objects.filter(name="Favorites", owner_id=self.owner.id).exists())


class ReadingLibraryModelTests(TestCase):
    def setUp(self) -> None:
        self.reader = User.objects.create_user("ann", password="pw-123456!")
        artist = Artist.objects.create(name="Jay-Z")
        album = Album.objects.create(title="The Blueprint", artist=artist)
        self.track = Track.objects.create(title="Renegade", album=album, track_number=12, duration_seconds=337)
        self.phrase = Phrase.objects.create(
            track=self.track,
            line_index=1,
            seconds=8,
            original="pop toasters",
            note="сленг: стреляют",
            origin=PhraseOrigin.TRANSLATION,
        )
        self.passage = Passage.objects.create(
            track=self.track, first_line=0, last_line=2, seconds=3, first_line_text="The renegade", meaning="…"
        )
        self.favorites = Collection.objects.get(owner=self.reader, is_default=True)

    def test_unclear_mark_unique_per_user_passage(self) -> None:
        UnclearMark.objects.create(user=self.reader, passage=self.passage)

        with self.assertRaises(IntegrityError), transaction.atomic():
            UnclearMark.objects.create(user=self.reader, passage=self.passage)

    def test_collection_item_accepts_phrase_target(self) -> None:
        item = CollectionItem.objects.create(collection=self.favorites, phrase=self.phrase)

        self.assertEqual(item.phrase, self.phrase)

    def test_collection_item_rejects_two_targets(self) -> None:
        with self.assertRaises(IntegrityError), transaction.atomic():
            CollectionItem.objects.create(collection=self.favorites, track=self.track, phrase=self.phrase)

    def test_phrase_unique_per_collection(self) -> None:
        CollectionItem.objects.create(collection=self.favorites, phrase=self.phrase)

        with self.assertRaises(IntegrityError), transaction.atomic():
            CollectionItem.objects.create(collection=self.favorites, phrase=self.phrase)


class PhraseCollectionApiTests(APITestCase):
    def setUp(self) -> None:
        self.reader = User.objects.create_user("ann", password="pw-123456!")
        artist = Artist.objects.create(name="Jay-Z")
        album = Album.objects.create(title="The Blueprint", artist=artist)
        self.track = Track.objects.create(title="Renegade", album=album, track_number=12, duration_seconds=337)
        self.phrase = Phrase.objects.create(
            track=self.track, line_index=1, seconds=8, original="pop toasters", translated="палят из пушек",
            note="toaster — сленг: пушка", origin=PhraseOrigin.TRANSLATION,
        )
        self.favorites = Collection.objects.get(owner=self.reader, is_default=True)
        self.items_url = f"/api/collections/{self.favorites.id}/items/"
        self.client.force_authenticate(self.reader)

    def save_phrase(self, payload: dict | None = None):
        return self.client.post(self.items_url, payload or {"phrase": self.phrase.id}, format="json")

    def test_save_phrase_to_collection(self) -> None:
        response = self.save_phrase()

        detail = response.data["phrase_detail"]
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual((detail["original"], detail["translated"]), ("pop toasters", "палят из пушек"))
        self.assertEqual((detail["track"], detail["track_title"]), (self.track.id, "Renegade"))

    def test_rejects_track_and_phrase_together(self) -> None:
        response = self.save_phrase({"phrase": self.phrase.id, "track": self.track.id})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(ONE_TARGET_MESSAGE, str(response.data))

    def test_duplicate_phrase_rejected(self) -> None:
        self.save_phrase()

        response = self.save_phrase()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(DUPLICATE_MESSAGE, str(response.data))

    def test_list_items_kind_phrase(self) -> None:
        self.save_phrase()
        self.client.post(self.items_url, {"track": self.track.id}, format="json")

        response = self.client.get(f"{self.items_url}?kind=phrase")

        self.assertEqual([item["phrase"] for item in response.data["results"]], [self.phrase.id])

    def test_saved_in_by_phrase(self) -> None:
        item = self.save_phrase()

        response = self.client.get(f"/api/saved/?phrase={self.phrase.id}")

        self.assertEqual(response.data, [{"collection": self.favorites.id, "item": item.data["id"]}])

    def test_regenerating_translation_removes_saved_phrase(self) -> None:
        self.save_phrase()
        lines = [LyricLine(0, 3.0, "The renegade"), LyricLine(1, 8.0, "where they pop toasters")]

        save_translation(self.track, lines, TranslationResult(lines=[], phrases=[]))

        self.assertFalse(self.favorites.items.exists())
