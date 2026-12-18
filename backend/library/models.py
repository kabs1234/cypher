from django.conf import settings
from django.db import models
from django.db.models import Q

from annotations.models import Passage, Phrase
from catalog.models import Term, TimeStampedModel, Track

DEFAULT_COLLECTION_NAME = "Favorites"


class Collection(TimeStampedModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="collections"
    )
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_collection_name_per_owner"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner})"


class CollectionItem(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name="items")
    track = models.ForeignKey(Track, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    term = models.ForeignKey(Term, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    phrase = models.ForeignKey(Phrase, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(track__isnull=False, term__isnull=True, phrase__isnull=True)
                | Q(track__isnull=True, term__isnull=False, phrase__isnull=True)
                | Q(track__isnull=True, term__isnull=True, phrase__isnull=False),
                name="collection_item_has_one_target",
            ),
            models.UniqueConstraint(
                fields=["collection", "track"],
                condition=Q(track__isnull=False),
                name="unique_track_per_collection",
            ),
            models.UniqueConstraint(
                fields=["collection", "term"],
                condition=Q(term__isnull=False),
                name="unique_term_per_collection",
            ),
            models.UniqueConstraint(
                fields=["collection", "phrase"],
                condition=Q(phrase__isnull=False),
                name="unique_phrase_per_collection",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.collection.name}: {self.track or self.term or self.phrase}"


class UnclearMark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="unclear_marks")
    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="unclear_marks")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "passage"], name="unique_unclear_mark"),
        ]

    def __str__(self) -> str:
        return f"{self.user} finds {self.passage} unclear"
