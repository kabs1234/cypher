import logging
from collections.abc import Callable

from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from catalog.models import AnnotationStatus, Track

from .generator import AnnotationClient, clear_annotations, generate_annotations, save_annotations
from .importer import ensure_lyrics
from .lrc import LyricLine, lines_for
from .lrclib import get_lrclib_client
from .models import ACTIVE_JOB_STATUSES, GenerationJob, JobStatus, Lyrics
from .sources import get_source_checker, keep_reachable_sources

ALREADY_RUNNING = "Annotations for this track are already being generated."
ALREADY_DONE = "This track is already annotated."
NOTHING_TO_ANNOTATE = "This track has no lyrics to annotate."
ERROR_MAX_LENGTH = 500

logger = logging.getLogger(__name__)


class GenerationConflict(Exception):
    pass


class NotGeneratable(Exception):
    pass


def annotatable_lines(lyrics: Lyrics) -> list[LyricLine]:
    if lyrics.is_instrumental:
        return []
    return lines_for(lyrics.synced_lrc, lyrics.plain_text)


@transaction.atomic
def enqueue_generation(track: Track, lyrics: Lyrics, user: User) -> GenerationJob:
    if track.jobs.filter(status__in=ACTIVE_JOB_STATUSES).exists():
        raise GenerationConflict(ALREADY_RUNNING)
    if track.annotation_status == AnnotationStatus.DONE and not user.is_staff:
        raise GenerationConflict(ALREADY_DONE)
    if not annotatable_lines(lyrics):
        raise NotGeneratable(NOTHING_TO_ANNOTATE)
    job = GenerationJob.objects.create(track=track, requested_by=user)
    Track.objects.filter(pk=track.pk).update(annotation_status=AnnotationStatus.QUEUED)
    return job


@transaction.atomic
def claim_next_job() -> GenerationJob | None:
    job = (
        GenerationJob.objects.select_for_update(skip_locked=True)
        .filter(status=JobStatus.QUEUED)
        .order_by("created_at")
        .first()
    )
    if job is None:
        return None
    job.status = JobStatus.RUNNING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at"])
    set_track_status(job.track, AnnotationStatus.RUNNING)
    return job


def run_job(job: GenerationJob, client_factory: Callable[[], AnnotationClient]) -> None:
    try:
        annotate_track(job.track, client_factory())
    except Exception as error:
        logger.exception("Generation job %s failed", job.id)
        finish_job(job, JobStatus.FAILED, str(error)[:ERROR_MAX_LENGTH])
        return
    finish_job(job, JobStatus.DONE, "")


def annotate_track(track: Track, client: AnnotationClient) -> None:
    lyrics = ensure_lyrics(track, get_lrclib_client())
    lines = [] if lyrics is None else annotatable_lines(lyrics)
    if not lines:
        raise NotGeneratable(NOTHING_TO_ANNOTATE)
    result = keep_reachable_sources(generate_annotations(track, lines, client), get_source_checker())
    with transaction.atomic():
        clear_annotations(track)
        save_annotations(track, lines, result)


def finish_job(job: GenerationJob, status: str, error: str) -> None:
    job.status = status
    job.error = error
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "error", "finished_at"])
    track_status = AnnotationStatus.DONE if status == JobStatus.DONE else AnnotationStatus.FAILED
    set_track_status(job.track, track_status)


@transaction.atomic
def reset_stale_jobs() -> int:
    stale = GenerationJob.objects.filter(status=JobStatus.RUNNING)
    track_ids = list(stale.values_list("track_id", flat=True))
    count = stale.update(status=JobStatus.QUEUED, started_at=None)
    Track.objects.filter(pk__in=track_ids).update(annotation_status=AnnotationStatus.QUEUED)
    return count


def set_track_status(track: Track, status: str) -> None:
    Track.objects.filter(pk=track.pk).update(annotation_status=status)
