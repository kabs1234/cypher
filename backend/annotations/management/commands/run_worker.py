import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandParser
from google import genai

from annotations.jobs import claim_next_job, reset_stale_jobs, run_job

IDLE_SECONDS = 2


def make_client() -> genai.Client:
    return genai.Client(api_key=settings.GEMINI_API_KEY)


class Command(BaseCommand):
    help = "Process queued annotation jobs."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--once", action="store_true", help="Process at most one job, then exit.")

    def handle(self, *args: str, **options: object) -> None:
        requeued = reset_stale_jobs()
        self.stdout.write(f"Worker started, requeued {requeued} interrupted job(s).")
        if options["once"]:
            self.process_one()
            return
        while True:
            if not self.process_one():
                time.sleep(IDLE_SECONDS)

    def process_one(self) -> bool:
        job = claim_next_job()
        if job is None:
            return False
        self.stdout.write(f"Running {job.step} for track {job.track_id} (job {job.id})")
        run_job(job, make_client)
        return True
