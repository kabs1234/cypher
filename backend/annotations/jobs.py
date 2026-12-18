import logging
from collections.abc import Callable

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from catalog.models import AnnotationStatus, Track

from .breakdown import generate_breakdown, save_breakdown
from .gemini import AnnotationClient
from .importer import ensure_lyrics
from .lrc import LyricLine, lines_for
from .lrclib import get_lrclib_client
from .models import ACTIVE_JOB_STATUSES, GenerationJob, GenerationStep, JobStatus, Lyrics
from .sources import get_source_checker, keep_reachable_sources
from .translation import generate_translation, save_translation

ALREADY_RUNNING = "Annotations for this track are already being generated."
STAFF_ONLY = "Only staff can generate content."
NOTHING_TO_ANNOTATE = "This track has no lyrics to annotate."
ERROR_MAX_LENGTH = 500
STEPS_TO_RUN = {
    GenerationStep.FULL: (GenerationStep.TRANSLATION, GenerationStep.BREAKDOWN),
    GenerationStep.TRANSLATION: (GenerationStep.TRANSLATION,),
    GenerationStep.BREAKDOWN: (GenerationStep.BREAKDOWN,),
}
STATUS_FIELD = {
    GenerationStep.TRANSLATION: "translation_status",
    GenerationStep.BREAKDOWN: "breakdown_status",
}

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
def enqueue_generation(track: Track, lyrics: Lyrics, user: User, step: str) -> GenerationJob:
    if not user.is_staff:
        raise PermissionDenied(STAFF_ONLY)
    if track.jobs.filter(status__in=ACTIVE_JOB_STATUSES).exists():
        raise GenerationConflict(ALREADY_RUNNING)
    if not annotatable_lines(lyrics):
        raise NotGeneratable(NOTHING_TO_ANNOTATE)
    job = GenerationJob.objects.create(track=track, requested_by=user, step=step)
    set_step_statuses(track, step, AnnotationStatus.QUEUED)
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
    set_step_statuses(job.track, job.step, AnnotationStatus.RUNNING)
    return job


def run_job(job: GenerationJob, client_factory: Callable[[], AnnotationClient]) -> None:
    try:
        lines = load_lines(job.track)
        client = client_factory()
    except Exception as error:
        logger.exception("Generation job %s failed", job.id)
        set_step_statuses(job.track, job.step, AnnotationStatus.FAILED)
        finish_job(job, str(error))
        return
    failures = [failure for step in STEPS_TO_RUN[job.step] if (failure := attempt_step(job, lines, step, client))]
    finish_job(job, "; ".join(failures))


def load_lines(track: Track) -> list[LyricLine]:
    lyrics = ensure_lyrics(track, get_lrclib_client())
    lines = [] if lyrics is None else annotatable_lines(lyrics)
    if not lines:
        raise NotGeneratable(NOTHING_TO_ANNOTATE)
    return lines


def attempt_step(job: GenerationJob, lines: list[LyricLine], step: str, client: AnnotationClient) -> str:
    try:
        run_step(job.track, lines, step, client)
    except Exception as error:
        logger.exception("Step %s of generation job %s failed", step, job.id)
        set_step_statuses(job.track, step, AnnotationStatus.FAILED)
        return f"{step}: {error}"
    set_step_statuses(job.track, step, AnnotationStatus.DONE)
    return ""


def run_step(track: Track, lines: list[LyricLine], step: str, client: AnnotationClient) -> None:
    if step == GenerationStep.TRANSLATION:
        save_translation(track, lines, generate_translation(track, lines, client))
        return
    result = keep_reachable_sources(generate_breakdown(track, lines, client), get_source_checker())
    save_breakdown(track, lines, result)


def finish_job(job: GenerationJob, error: str) -> None:
    job.status = JobStatus.FAILED if error else JobStatus.DONE
    job.error = error[:ERROR_MAX_LENGTH]
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "error", "finished_at"])


@transaction.atomic
def reset_stale_jobs() -> int:
    stale = list(GenerationJob.objects.filter(status=JobStatus.RUNNING).select_related("track"))
    GenerationJob.objects.filter(pk__in=[job.pk for job in stale]).update(status=JobStatus.QUEUED, started_at=None)
    for job in stale:
        set_step_statuses(job.track, job.step, AnnotationStatus.QUEUED)
    return len(stale)


def set_step_statuses(track: Track, step: str, status: str) -> None:
    fields = {STATUS_FIELD[single]: status for single in STEPS_TO_RUN[step]}
    Track.objects.filter(pk=track.pk).update(**fields)
