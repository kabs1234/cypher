from collections.abc import Sequence
from typing import NamedTuple, Protocol, TypeVar

from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from catalog.models import Track

from .lrc import LyricLine

HTTP_TOO_MANY_REQUESTS = 429
QUOTA_EXHAUSTED = "Gemini's free quota is used up for now. Try again later."
NO_ANSWER = "Gemini returned no answer for this track."
BAD_ANSWER = "Gemini's answer didn't match the annotation format."

Answer = TypeVar("Answer", bound=BaseModel)


class GenerationFailed(Exception):
    pass


class SaveReport(NamedTuple):
    saved: int
    dropped: int


class ModelsApi(Protocol):
    def generate_content(self, **kwargs: object) -> object: ...


class AnnotationClient(Protocol):
    models: ModelsApi


class Prompt(NamedTuple):
    model: str
    system_instruction: str
    request_text: str


def request_structured(client: AnnotationClient, prompt: Prompt, schema: type[Answer]) -> Answer:
    answer = send_request(client, prompt, schema)
    if not answer:
        raise GenerationFailed(NO_ANSWER)
    try:
        return schema.model_validate_json(answer)
    except ValidationError as error:
        raise GenerationFailed(BAD_ANSWER) from error


def send_request(client: AnnotationClient, prompt: Prompt, schema: type[BaseModel]) -> str | None:
    config = types.GenerateContentConfig(
        system_instruction=prompt.system_instruction,
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
    )
    try:
        response = client.models.generate_content(model=prompt.model, contents=prompt.request_text, config=config)
    except errors.ClientError as error:
        if error.code == HTTP_TOO_MANY_REQUESTS:
            raise GenerationFailed(QUOTA_EXHAUSTED) from error
        raise
    return response.text


def describe_track(track: Track, lines: Sequence[LyricLine]) -> str:
    numbered = "\n".join(f"{line.index}: {line.text}" for line in lines)
    return (
        f"Track: {track.title}\nArtist: {track.album.artist.name}\nAlbum: {track.album.title}\n\n"
        f"Lyric lines:\n{numbered}"
    )
