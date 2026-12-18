from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings

from annotations.generator import AnnotationItem, AnnotationSet
from annotations.jobs import claim_next_job, reset_stale_jobs, run_job
from annotations.models import GenerationJob, JobStatus, Lyrics
from catalog.models import Album, AnnotationStatus, Artist, Term, TermType, Track, TrackReference

ITEM = AnnotationItem(
    line_index=0,
    quote="Compton",
    term_name="Compton",
    term_type="place",
    explanation="A city.",
    explanation_ru="Город.",
    sources=["https://example.com/compton"],
    context_note="His hometown.",
)


def no_client() -> object:
    return object()


class FixedChecker:
    def __init__(self, is_reachable: bool) -> None:
        self.answer = is_reachable

    def is_reachable(self, url: str) -> bool:
        return self.answer


class FixedChecker:
    def __init__(self, is_reachable: bool) -> None:
        self.answer = is_reachable

    def is_reachable(self, url: str) -> bool:
        return self.answer


class JobTests(TestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Kendrick Lamar")
        album = Album.objects.create(title="DAMN.", artist=artist)
        self.track = Track.objects.create(title="DNA.", album=album, duration_seconds=185)
        self.other = Track.objects.create(title="HUMBLE.", album=album, duration_seconds=177)
        Lyrics.objects.create(track=self.track, synced_lrc="[00:02.00] Born in Compton")
        self.user = User.objects.create_user("ann", password="pw-123456!")
        self.checker = FixedChecker(is_reachable=True)
        patcher = patch("annotations.jobs.get_source_checker", side_effect=lambda: self.checker)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.checker = FixedChecker(is_reachable=True)
        patcher = patch("annotations.jobs.get_source_checker", side_effect=lambda: self.checker)
        patcher.start()
        self.addCleanup(patcher.stop)

    def queue(self, track: Track) -> GenerationJob:
        return GenerationJob.objects.create(track=track, requested_by=self.user)

    def test_claim_takes_oldest_queued_job_and_marks_it_running(self) -> None:
        first = self.queue(self.track)
        self.queue(self.other)

        claimed = claim_next_job()

        self.assertEqual(claimed.id, first.id)
        self.assertEqual(claimed.status, JobStatus.RUNNING)
        self.assertIsNotNone(claimed.started_at)
        self.track.refresh_from_db()
        self.assertEqual(self.track.annotation_status, AnnotationStatus.RUNNING)

    def test_claim_with_nothing_queued_returns_none(self) -> None:
        self.assertIsNone(claim_next_job())

    @patch("annotations.jobs.generate_annotations", return_value=AnnotationSet(items=[ITEM]))
    def test_run_job_saves_annotations_and_marks_done(self, generate: object) -> None:
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        job.refresh_from_db()
        self.track.refresh_from_db()
        self.assertEqual((job.status, self.track.annotation_status), (JobStatus.DONE, AnnotationStatus.DONE))
        self.assertEqual(TrackReference.objects.filter(track=self.track).count(), 1)

    @patch("annotations.jobs.generate_annotations", return_value=AnnotationSet(items=[ITEM]))
    def test_annotation_with_only_dead_sources_is_not_saved(self, generate: object) -> None:
        self.checker = FixedChecker(is_reachable=False)
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        self.assertFalse(TrackReference.objects.filter(track=self.track).exists())

    @patch("annotations.jobs.generate_annotations", return_value=AnnotationSet(items=[ITEM]))
    def test_annotation_with_only_dead_sources_is_not_saved(self, generate: object) -> None:
        self.checker = FixedChecker(is_reachable=False)
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        self.assertFalse(TrackReference.objects.filter(track=self.track).exists())

    @patch("annotations.jobs.generate_annotations", return_value=AnnotationSet(items=[ITEM]))
    def test_regeneration_replaces_old_references(self, generate: object) -> None:
        old_term = Term.objects.create(name="Old", type=TermType.OTHER, explanation="x", sources="x")
        TrackReference.objects.create(track=self.track, term=old_term, timestamp_seconds=1, context_note="x")
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        self.assertEqual(list(self.track.references.values_list("term__name", flat=True)), ["Compton"])

    @patch("annotations.jobs.generate_annotations", side_effect=RuntimeError("model exploded"))
    def test_failure_marks_job_and_track_failed(self, generate: object) -> None:
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        job.refresh_from_db()
        self.track.refresh_from_db()
        self.assertEqual((job.status, self.track.annotation_status), (JobStatus.FAILED, AnnotationStatus.FAILED))
        self.assertIn("model exploded", job.error)

    def test_reset_stale_jobs_requeues_running_jobs(self) -> None:
        claim_next_job_for(self.queue(self.track))

        count = reset_stale_jobs()

        self.assertEqual(count, 1)
        self.assertEqual(GenerationJob.objects.get().status, JobStatus.QUEUED)
        self.track.refresh_from_db()
        self.assertEqual(self.track.annotation_status, AnnotationStatus.QUEUED)

    @override_settings(GEMINI_API_KEY="test-key")
    @patch("annotations.jobs.generate_annotations", return_value=AnnotationSet(items=[]))
    def test_worker_once_processes_one_job(self, generate: object) -> None:
        self.queue(self.track)

        call_command("run_worker", "--once", stdout=StringIO())

        self.assertEqual(GenerationJob.objects.get().status, JobStatus.DONE)

    def test_track_api_shows_failure_reason(self) -> None:
        job = self.queue(self.track)
        GenerationJob.objects.filter(pk=job.pk).update(status=JobStatus.FAILED, error="LRCLIB timed out")
        Track.objects.filter(pk=self.track.pk).update(annotation_status=AnnotationStatus.FAILED)

        response = self.client.get(f"/api/tracks/{self.track.id}/")

        self.assertEqual(response.json()["annotation_error"], "LRCLIB timed out")


def claim_next_job_for(job: GenerationJob) -> GenerationJob:
    claimed = claim_next_job()
    assert claimed is not None and claimed.id == job.id
    return claimed
