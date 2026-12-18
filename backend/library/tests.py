from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Album, Artist, Term, TermType, Track

from .models import Collection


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
