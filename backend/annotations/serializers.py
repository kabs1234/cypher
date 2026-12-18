from rest_framework import serializers

from .models import GenerationJob, GenerationStep


class LyricLineSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    seconds = serializers.FloatField(allow_null=True)
    text = serializers.CharField()


class LyricsSerializer(serializers.Serializer):
    is_instrumental = serializers.BooleanField()
    has_synced = serializers.BooleanField()
    lines = LyricLineSerializer(many=True)


class SearchResultSerializer(serializers.Serializer):
    lrclib_id = serializers.IntegerField()
    track = serializers.CharField()
    artist = serializers.CharField()
    album = serializers.CharField()
    duration_seconds = serializers.IntegerField()
    has_synced = serializers.BooleanField()
    already_imported_track_id = serializers.IntegerField(allow_null=True)


class ImportRequestSerializer(serializers.Serializer):
    lrclib_id = serializers.IntegerField(min_value=1)


class GenerationJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = GenerationJob
        fields = ["id", "step", "status", "track", "error", "created_at", "started_at", "finished_at"]


class GenerateRequestSerializer(serializers.Serializer):
    step = serializers.ChoiceField(choices=GenerationStep.choices, default=GenerationStep.FULL)


class RegenerationImpactSerializer(serializers.Serializer):
    saved_phrases = serializers.IntegerField()
    unclear_marks = serializers.IntegerField()
