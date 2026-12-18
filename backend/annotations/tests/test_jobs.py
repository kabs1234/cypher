from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase, override_settings

from annotations.breakdown import BreakdownResult, PassageItem, TermItem
from annotations.gemini import QUOTA_EXHAUSTED, GenerationFailed
from annotations.jobs import (
    GenerationConflict,
    claim_next_job,
    enqueue_generation,
    reset_stale_jobs,
    run_job,
)
from annotations.models import GenerationJob, GenerationStep, JobStatus, LineTranslation, Lyrics, Passage, Phrase
from annotations.translation import TranslatedLine, TranslationResult
from catalog.models import Album, AnnotationStatus, Artist, Term, TermType, Track

ITEM = TermItem(
    line_index=0,
    quote="Compton",
    term_name="Compton",
    term_type="place",
    explanation="A city.",
    explanation_ru="Город.",
    sources=["https://example.com/compton"],
    note="His hometown.",
)
PASSAGE = PassageItem(first_line=0, last_line=0, wordplay="", meaning="Он из Комптона.", interpretation="")
BREAKDOWN = BreakdownResult(passages=[PASSAGE], terms=[ITEM])
EMPTY_BREAKDOWN = BreakdownResult(passages=[], terms=[])
TRANSLATION = TranslationResult(lines=[TranslatedLine(line_index=0, text="Родился в Комптоне")], phrases=[])


def no_client() -> object:
    return object()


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
        self.lyrics = Lyrics.objects.create(track=self.track, synced_lrc="[00:02.00] Born in Compton")
        self.staff = User.objects.create_user("editor", password="pw-123456!", is_staff=True)
        self.checker = FixedChecker(is_reachable=True)
        patcher = patch("annotations.jobs.get_source_checker", side_effect=lambda: self.checker)
        patcher.start()
        self.addCleanup(patcher.stop)

    def queue(self, track: Track, step: str = GenerationStep.BREAKDOWN) -> GenerationJob:
        return GenerationJob.objects.create(track=track, requested_by=self.staff, step=step)

    def statuses(self) -> tuple[str, str]:
        self.track.refresh_from_db()
        return (self.track.translation_status, self.track.breakdown_status)

    def test_claim_takes_oldest_queued_job_and_marks_it_running(self) -> None:
        first = self.queue(self.track)
        self.queue(self.other)

        claimed = claim_next_job()

        self.assertEqual(claimed.id, first.id)
        self.assertEqual(claimed.status, JobStatus.RUNNING)
        self.assertIsNotNone(claimed.started_at)
        self.assertEqual(self.statuses(), (AnnotationStatus.NONE, AnnotationStatus.RUNNING))

    def test_claim_with_nothing_queued_returns_none(self) -> None:
        self.assertIsNone(claim_next_job())

    @patch("annotations.jobs.generate_breakdown", return_value=BREAKDOWN)
    def test_breakdown_job_saves_and_marks_done(self, generate: object) -> None:
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.DONE)
        self.assertEqual(self.statuses(), (AnnotationStatus.NONE, AnnotationStatus.DONE))
        self.assertEqual(Phrase.objects.filter(track=self.track).count(), 1)
        self.assertEqual(Passage.objects.filter(track=self.track).count(), 1)

    @patch("annotations.jobs.generate_translation", return_value=TRANSLATION)
    def test_translation_job_sets_only_translation_status(self, generate: object) -> None:
        Track.objects.filter(pk=self.track.pk).update(breakdown_status=AnnotationStatus.DONE)
        job = claim_next_job_for(self.queue(self.track, GenerationStep.TRANSLATION))

        run_job(job, no_client)

        self.assertEqual(self.statuses(), (AnnotationStatus.DONE, AnnotationStatus.DONE))
        self.assertEqual(LineTranslation.objects.get().text, "Родился в Комптоне")

    @patch("annotations.jobs.generate_breakdown", return_value=BREAKDOWN)
    @patch("annotations.jobs.generate_translation", return_value=TRANSLATION)
    def test_full_job_runs_both_steps(self, translate: object, breakdown: object) -> None:
        job = claim_next_job_for(self.queue(self.track, GenerationStep.FULL))

        run_job(job, no_client)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.DONE)
        self.assertEqual(self.statuses(), (AnnotationStatus.DONE, AnnotationStatus.DONE))
        self.assertTrue(LineTranslation.objects.exists())
        self.assertTrue(Passage.objects.exists())

    @patch("annotations.jobs.generate_breakdown", return_value=BREAKDOWN)
    @patch("annotations.jobs.generate_translation", side_effect=GenerationFailed(QUOTA_EXHAUSTED))
    def test_full_job_continues_after_translation_fails(self, translate: object, breakdown: object) -> None:
        job = claim_next_job_for(self.queue(self.track, GenerationStep.FULL))

        run_job(job, no_client)

        job.refresh_from_db()
        self.assertEqual(self.statuses(), (AnnotationStatus.FAILED, AnnotationStatus.DONE))
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertTrue(job.error.startswith("translation: "))
        self.assertIn(QUOTA_EXHAUSTED, job.error)

    @patch("annotations.jobs.generate_breakdown", return_value=BREAKDOWN)
    def test_term_with_only_dead_sources_is_not_saved(self, generate: object) -> None:
        self.checker = FixedChecker(is_reachable=False)
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        self.assertFalse(Phrase.objects.filter(track=self.track).exists())

    @patch("annotations.jobs.generate_breakdown", return_value=BREAKDOWN)
    def test_regeneration_replaces_old_breakdown_phrases(self, generate: object) -> None:
        old_term = Term.objects.create(name="Old", type=TermType.OTHER, explanation="x", sources="x")
        Phrase.objects.create(track=self.track, term=old_term, line_index=0, seconds=1, original="Born", origin="breakdown")
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        self.assertEqual(list(self.track.phrases.values_list("term__name", flat=True)), ["Compton"])

    @patch("annotations.jobs.generate_breakdown", side_effect=RuntimeError("model exploded"))
    def test_failure_marks_job_and_step_failed(self, generate: object) -> None:
        job = claim_next_job_for(self.queue(self.track))

        run_job(job, no_client)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertEqual(self.statuses(), (AnnotationStatus.NONE, AnnotationStatus.FAILED))
        self.assertIn("model exploded", job.error)

    def test_enqueue_marks_step_statuses_queued(self) -> None:
        job = enqueue_generation(self.track, self.lyrics, self.staff, GenerationStep.BREAKDOWN)

        self.assertEqual(job.step, GenerationStep.BREAKDOWN)
        self.assertEqual(self.statuses(), (AnnotationStatus.NONE, AnnotationStatus.QUEUED))

    def test_enqueue_rejects_non_staff(self) -> None:
        reader = User.objects.create_user("ann", password="pw-123456!")

        with self.assertRaises(PermissionDenied):
            enqueue_generation(self.track, self.lyrics, reader, GenerationStep.FULL)

    def test_enqueue_allows_staff_on_done_track(self) -> None:
        Track.objects.filter(pk=self.track.pk).update(
            translation_status=AnnotationStatus.DONE, breakdown_status=AnnotationStatus.DONE
        )

        job = enqueue_generation(self.track, self.lyrics, self.staff, GenerationStep.FULL)

        self.assertEqual(job.status, JobStatus.QUEUED)

    def test_enqueue_rejects_second_active_job(self) -> None:
        enqueue_generation(self.track, self.lyrics, self.staff, GenerationStep.TRANSLATION)

        with self.assertRaises(GenerationConflict):
            enqueue_generation(self.track, self.lyrics, self.staff, GenerationStep.BREAKDOWN)

    def test_reset_stale_jobs_requeues_step_statuses(self) -> None:
        claim_next_job_for(self.queue(self.track, GenerationStep.TRANSLATION))

        count = reset_stale_jobs()

        self.assertEqual(count, 1)
        self.assertEqual(GenerationJob.objects.get().status, JobStatus.QUEUED)
        self.assertEqual(self.statuses(), (AnnotationStatus.QUEUED, AnnotationStatus.NONE))

    @override_settings(GEMINI_API_KEY="test-key")
    @patch("annotations.jobs.generate_breakdown", return_value=EMPTY_BREAKDOWN)
    def test_worker_once_processes_one_job(self, generate: object) -> None:
        self.queue(self.track)

        call_command("run_worker", "--once", stdout=StringIO())

        self.assertEqual(GenerationJob.objects.get().status, JobStatus.DONE)


def claim_next_job_for(job: GenerationJob) -> GenerationJob:
    claimed = claim_next_job()
    if claimed is None or claimed.id != job.id:
        raise AssertionError(f"Expected to claim job {job.id}, got {claimed}")
    return claimed
