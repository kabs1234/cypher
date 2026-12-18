from rest_framework import serializers

from annotations.models import Phrase
from catalog.serializers import TermSerializer, TrackSerializer

from .models import Collection, CollectionItem

ONE_TARGET_MESSAGE = "Send exactly one of track, term or phrase."
DUPLICATE_MESSAGE = "This item is already in the collection."
DUPLICATE_NAME_MESSAGE = "You already have a collection with this name."


class CollectionSerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Collection
        fields = ["id", "name", "description", "is_default", "item_count", "created_at", "updated_at"]
        read_only_fields = ["is_default"]

    def validate_name(self, value: str) -> str:
        owner = self.context["request"].user
        same_name = Collection.objects.filter(owner=owner, name=value)
        if self.instance is not None:
            same_name = same_name.exclude(pk=self.instance.pk)
        if same_name.exists():
            raise serializers.ValidationError(DUPLICATE_NAME_MESSAGE)
        return value


class SavedPhraseSerializer(serializers.ModelSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)
    term_detail = TermSerializer(source="term", read_only=True)

    class Meta:
        model = Phrase
        fields = ["id", "track", "track_title", "original", "translated", "note", "term_detail"]


class CollectionItemSerializer(serializers.ModelSerializer):
    track_detail = TrackSerializer(source="track", read_only=True)
    term_detail = TermSerializer(source="term", read_only=True)
    phrase_detail = SavedPhraseSerializer(source="phrase", read_only=True)

    class Meta:
        model = CollectionItem
        fields = ["id", "track", "term", "phrase", "added_at", "track_detail", "term_detail", "phrase_detail"]

    def validate(self, attrs: dict) -> dict:
        track, term, phrase = attrs.get("track"), attrs.get("term"), attrs.get("phrase")
        if [track, term, phrase].count(None) != 2:
            raise serializers.ValidationError(ONE_TARGET_MESSAGE)
        collection = self.context["collection"]
        if collection.items.filter(track=track, term=term, phrase=phrase).exists():
            raise serializers.ValidationError(DUPLICATE_MESSAGE)
        return attrs


class SavedInSerializer(serializers.Serializer):
    collection = serializers.IntegerField()
    item = serializers.IntegerField()
