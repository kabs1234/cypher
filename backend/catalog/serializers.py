from rest_framework import serializers

from .models import Album, AnnotationStatus, Artist, Term, Track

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
    generation_error = serializers.SerializerMethodField()
    passage_count = serializers.SerializerMethodField()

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
            "translation_status",
            "breakdown_status",
            "generation_error",
            "passage_count",
            *TIMESTAMP_FIELDS,
        ]
        read_only_fields = ["lrclib_id", "translation_status", "breakdown_status"]

    def get_generation_error(self, track: Track) -> str | None:
        if not self.is_staff_request():
            return None
        if AnnotationStatus.FAILED not in (track.translation_status, track.breakdown_status):
            return None
        latest_job = track.jobs.order_by("-created_at").first()
        return None if latest_job is None else latest_job.error

    def is_staff_request(self) -> bool:
        request = self.context.get("request")
        return request is not None and request.user.is_staff

    def get_passage_count(self, track: Track) -> int:
        annotated = getattr(track, "passage_count", None)
        return track.passages.count() if annotated is None else annotated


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
