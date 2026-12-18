from django.db.models import Q
from rest_framework import serializers

from catalog.serializers import TermSerializer

from .jobs import annotatable_lines
from .models import PHRASE_NEEDS_CONTENT, LineTranslation, Lyrics, Passage, Phrase
from .timing import opening_of, seconds_for

TIMESTAMP_FIELDS = ["created_at", "updated_at"]
REVERSED_RANGE = "The first line can't come after the last line."
OVERLAPPING_RANGE = "These lines overlap another passage on this track."
LINE_OUT_OF_RANGE = "The track's lyrics have no line with this number."


class LineTranslationSerializer(serializers.ModelSerializer):
    class Meta:
        model = LineTranslation
        fields = ["id", "track", "line_index", "text"]
        read_only_fields = ["track", "line_index"]


class PhraseSerializer(serializers.ModelSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)
    term_detail = TermSerializer(source="term", read_only=True)

    class Meta:
        model = Phrase
        fields = [
            "id",
            "track",
            "track_title",
            "line_index",
            "seconds",
            "original",
            "translated",
            "note",
            "term",
            "term_detail",
            "origin",
            *TIMESTAMP_FIELDS,
        ]
        read_only_fields = ["track", "line_index", "seconds", "original", "origin"]

    def validate(self, attrs: dict) -> dict:
        note = attrs.get("note", self.instance.note)
        term = attrs.get("term", self.instance.term)
        if not note.strip() and term is None:
            raise serializers.ValidationError(PHRASE_NEEDS_CONTENT)
        return attrs


class PassageSerializer(serializers.ModelSerializer):
    is_unclear = serializers.SerializerMethodField()
    unclear_count = serializers.SerializerMethodField()

    class Meta:
        model = Passage
        fields = [
            "id",
            "track",
            "first_line",
            "last_line",
            "seconds",
            "first_line_text",
            "wordplay",
            "meaning",
            "interpretation",
            "is_unclear",
            "unclear_count",
            *TIMESTAMP_FIELDS,
        ]
        read_only_fields = ["track", "seconds", "first_line_text"]

    def get_is_unclear(self, passage: Passage) -> bool:
        user = self.context["request"].user
        return user.is_authenticated and passage.unclear_marks.filter(user=user).exists()

    def get_unclear_count(self, passage: Passage) -> int | None:
        if not self.context["request"].user.is_staff:
            return None
        counted = getattr(passage, "unclear_count", None)
        return passage.unclear_marks.count() if counted is None else counted

    def validate(self, attrs: dict) -> dict:
        first_line = attrs.get("first_line", self.instance.first_line)
        last_line = attrs.get("last_line", self.instance.last_line)
        if first_line > last_line:
            raise serializers.ValidationError(REVERSED_RANGE)
        overlapping = Passage.objects.filter(track=self.instance.track).exclude(pk=self.instance.pk)
        if overlapping.filter(Q(first_line__lte=last_line) & Q(last_line__gte=first_line)).exists():
            raise serializers.ValidationError(OVERLAPPING_RANGE)
        return attrs

    def update(self, instance: Passage, validated_data: dict) -> Passage:
        if validated_data.get("first_line", instance.first_line) != instance.first_line:
            validated_data = {**validated_data, **anchor_fields(instance, validated_data["first_line"])}
        instance.unclear_marks.all().delete()
        return super().update(instance, validated_data)


def anchor_fields(passage: Passage, first_line: int) -> dict:
    lyrics = Lyrics.objects.filter(track=passage.track).first()
    lines = [] if lyrics is None else annotatable_lines(lyrics)
    if not lines:
        return {}
    if first_line >= len(lines):
        raise serializers.ValidationError({"first_line": [LINE_OUT_OF_RANGE]})
    return {
        "seconds": seconds_for(passage.track, lines, first_line),
        "first_line_text": opening_of(lines[first_line].text),
    }


class NeedsReviewSerializer(PassageSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)
    album_title = serializers.CharField(source="track.album.title", read_only=True)

    class Meta(PassageSerializer.Meta):
        fields = [*PassageSerializer.Meta.fields, "track_title", "album_title"]
