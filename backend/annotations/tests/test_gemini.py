from unittest.mock import patch

from django.test import SimpleTestCase
from google.genai import errors
from pydantic import BaseModel

from annotations.gemini import MODEL_BUSY, GenerationFailed, Prompt, request_structured

from .fakes import answered, fake_client

PROMPT = Prompt(model="gemini-test", system_instruction="Be brief.", request_text="Lines")


class Echo(BaseModel):
    text: str


def busy() -> errors.ServerError:
    return errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})


@patch("annotations.gemini.wait")
class RetryTests(SimpleTestCase):
    def test_busy_model_is_retried_once_after_a_minute(self, wait) -> None:
        client, models = fake_client(busy(), answered(Echo(text="ok")))

        result = request_structured(client, PROMPT, Echo)

        self.assertEqual(result.text, "ok")
        self.assertEqual(len(models.calls), 2)
        wait.assert_called_once_with(60)

    def test_gives_up_after_one_retry_to_save_daily_quota(self, wait) -> None:
        client, models = fake_client(busy(), busy(), answered(Echo(text="too late")))

        with self.assertRaisesMessage(GenerationFailed, MODEL_BUSY):
            request_structured(client, PROMPT, Echo)

        self.assertEqual(len(models.calls), 2)

    def test_client_errors_are_not_retried(self, wait) -> None:
        client, models = fake_client(errors.ClientError(400, {"error": {"message": "bad request"}}))

        with self.assertRaises(errors.ClientError):
            request_structured(client, PROMPT, Echo)

        self.assertEqual(len(models.calls), 1)
        wait.assert_not_called()
