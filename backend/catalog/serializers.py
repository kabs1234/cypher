from rest_framework import serializers

from .models import (
    Album,
    AnnotationStatus,
    Artist,
    Term,
    Track,
    TrackReference,
    format_seconds,
    timestamp_out_of_range_message,
)

TIMESTAMP_FIELDS = ["created_at", "updated_at"]


class ArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = ["id", "name", "city_region", "active_since", "bio", *TIMESTAMP_FIELDS]


class AlbumSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.name", read_only=True)

    class Meta:
        model = Album
        fields = [
            "id",
            "title",
            "release_year",
            "artist",
            "artist_name",
            "overview",
            "overview_status",
            *TIMESTAMP_FIELDS,
        ]


class TrackSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    artist = serializers.IntegerField(source="album.artist_id", read_only=True)
    artist_name = serializers.CharField(source="album.artist.name", read_only=True)
    annotation_error = serializers.SerializerMethodField()
    reference_count = serializers.SerializerMethodField()

    class Meta:
        model = Track
        fields = [
            "id",
            "title",
            "album",
            "album_title",
            "artist",
            "artist_name",
            "track_number",
            "duration_seconds",
            "lrclib_id",
            "annotation_status",
            "annotation_error",
            "reference_count",
            *TIMESTAMP_FIELDS,
        ]
        read_only_fields = ["lrclib_id", "annotation_status"]

    def get_annotation_error(self, track: Track) -> str | None:
        if track.annotation_status != AnnotationStatus.FAILED:
            return None
        latest_job = track.jobs.order_by("-created_at").first()
        return None if latest_job is None else latest_job.error

    def get_reference_count(self, track: Track) -> int:
        annotated = getattr(track, "reference_count", None)
        return track.references.count() if annotated is None else annotated


class TermSerializer(serializers.ModelSerializer):
    class Meta:
        model = Term
        fields = [
            "id",
            "name",
            "type",
            "explanation",
            "explanation_ru",
            "sources",
            "status",
            "notes",
            *TIMESTAMP_FIELDS,
        ]


class TrackReferenceSerializer(serializers.ModelSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)
    term_name = serializers.CharField(source="term.name", read_only=True)
    term_type = serializers.CharField(source="term.type", read_only=True)
    timestamp = serializers.SerializerMethodField()
    term_detail = TermSerializer(source="term", read_only=True)

    class Meta:
        model = TrackReference
        fields = [
            "id",
            "track",
            "track_title",
            "term",
            "term_name",
            "term_type",
            "timestamp_seconds",
            "timestamp",
            "context_note",
            "line_index",
            "quote",
            "term_detail",
            *TIMESTAMP_FIELDS,
        ]

    def get_timestamp(self, reference: TrackReference) -> str:
        return format_seconds(reference.timestamp_seconds)

    def validate(self, attrs: dict) -> dict:
        track = attrs.get("track", getattr(self.instance, "track", None))
        timestamp_seconds = attrs.get(
            "timestamp_seconds", getattr(self.instance, "timestamp_seconds", None)
        )
        if timestamp_seconds > track.duration_seconds:
            raise serializers.ValidationError(
                {"timestamp_seconds": timestamp_out_of_range_message(track)}
            )
        return attrs
