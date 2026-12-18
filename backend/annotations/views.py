from django.conf import settings
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Track
from catalog.serializers import TrackSerializer
from library.models import CollectionItem, UnclearMark

from .importer import ensure_lyrics, import_lrclib_record
from .jobs import GenerationConflict, NotGeneratable, annotatable_lines, enqueue_generation
from .lrc import parse_lrc
from .lrclib import LrclibRecord, LrclibUnavailable, get_lrclib_client
from .models import GenerationStep, Lyrics, PhraseOrigin
from .serializers import (
    GenerateRequestSerializer,
    GenerationJobSerializer,
    ImportRequestSerializer,
    LyricsSerializer,
    RegenerationImpactSerializer,
    SearchResultSerializer,
)

NO_LYRICS = "No lyrics found for this track."
NO_RECORD = "LRCLIB has no song with this id."
QUERY_REQUIRED = "Send a search query in q."


class LyricsServiceUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The lyrics service is unavailable."


class GenerationNotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "AI generation isn't configured."


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT


class Unprocessable(APIException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY


def load_lyrics(track: Track) -> Lyrics:
    try:
        lyrics = ensure_lyrics(track, get_lrclib_client())
    except LrclibUnavailable as error:
        raise LyricsServiceUnavailable() from error
    if lyrics is None:
        raise NotFound(NO_LYRICS)
    return lyrics


class LyricsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: LyricsSerializer})
    def get(self, request: Request, pk: int) -> Response:
        lyrics = load_lyrics(get_object_or_404(Track, pk=pk))
        payload = {
            "is_instrumental": lyrics.is_instrumental,
            "has_synced": bool(parse_lrc(lyrics.synced_lrc)),
            "lines": [line._asdict() for line in annotatable_lines(lyrics)],
        }
        return Response(payload)


class LrclibSearchView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(
        parameters=[OpenApiParameter("q", OpenApiTypes.STR, required=True)],
        responses={200: SearchResultSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        query = request.query_params.get("q", "").strip()
        if not query:
            raise ValidationError({"q": [QUERY_REQUIRED]})
        try:
            records = get_lrclib_client().search(query)
        except LrclibUnavailable as error:
            raise LyricsServiceUnavailable() from error
        unique_records = drop_duplicate_uploads(records)
        return Response([describe_result(record) for record in unique_records])


def drop_duplicate_uploads(records: list[LrclibRecord]) -> list[LrclibRecord]:
    best: dict[tuple[str, str], LrclibRecord] = {}
    for record in records:
        key = record_key(record)
        if key not in best or (record.synced and not best[key].synced):
            best[key] = record
    return list(best.values())


def record_key(record: LrclibRecord) -> tuple[str, str]:
    return (comparable_name(record.artist), comparable_name(record.track))


def comparable_name(name: str) -> str:
    return "".join(character for character in name.casefold() if character.isalnum())


def describe_result(record: LrclibRecord) -> dict:
    return {
        "lrclib_id": record.id,
        "track": record.track,
        "artist": record.artist,
        "album": record.album,
        "duration_seconds": record.duration_seconds,
        "has_synced": bool(record.synced),
        "already_imported_track_id": find_existing_track_id(record),
    }


def find_existing_track_id(record: LrclibRecord) -> int | None:
    by_id = Track.objects.filter(lrclib_id=record.id)
    by_name = Track.objects.filter(title__iexact=record.track, album__artist__name__iexact=record.artist)
    match = by_id.first() or by_name.first()
    return None if match is None else match.id


class TrackImportView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(request=ImportRequestSerializer, responses={200: TrackSerializer, 201: TrackSerializer})
    def post(self, request: Request) -> Response:
        serializer = ImportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record = get_lrclib_client().get(serializer.validated_data["lrclib_id"])
        except LrclibUnavailable as error:
            raise LyricsServiceUnavailable() from error
        if record is None:
            raise NotFound(NO_RECORD)
        track, created = import_lrclib_record(record)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(TrackSerializer(track, context={"request": request}).data, status=code)


class GenerateView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(request=GenerateRequestSerializer, responses={202: GenerationJobSerializer})
    def post(self, request: Request, pk: int) -> Response:
        serializer = GenerateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not settings.GEMINI_API_KEY:
            raise GenerationNotConfigured()
        track = get_object_or_404(Track, pk=pk)
        lyrics = load_lyrics(track)
        try:
            job = enqueue_generation(track, lyrics, request.user, serializer.validated_data["step"])
        except GenerationConflict as error:
            raise Conflict(str(error)) from error
        except NotGeneratable as error:
            raise Unprocessable(str(error)) from error
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


PHRASE_ORIGINS_REPLACED = {
    GenerationStep.FULL: [PhraseOrigin.TRANSLATION, PhraseOrigin.BREAKDOWN],
    GenerationStep.TRANSLATION: [PhraseOrigin.TRANSLATION],
    GenerationStep.BREAKDOWN: [PhraseOrigin.BREAKDOWN],
}


class RegenerationImpactView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(
        parameters=[OpenApiParameter("step", OpenApiTypes.STR, enum=GenerationStep.values)],
        responses={200: RegenerationImpactSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        track = get_object_or_404(Track, pk=pk)
        serializer = GenerateRequestSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        step = serializer.validated_data["step"]
        saved_phrases = CollectionItem.objects.filter(
            phrase__track=track, phrase__origin__in=PHRASE_ORIGINS_REPLACED[step]
        ).count()
        replaces_passages = step != GenerationStep.TRANSLATION
        unclear_marks = UnclearMark.objects.filter(passage__track=track).count() if replaces_passages else 0
        return Response({"saved_phrases": saved_phrases, "unclear_marks": unclear_marks})
