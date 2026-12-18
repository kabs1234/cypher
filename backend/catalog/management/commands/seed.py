import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from annotations.models import Passage, Phrase
from catalog.models import Album, AnnotationStatus, Artist, Term, Track

SEED_DATA_DIR = Path(__file__).resolve().parents[2] / "seed_data"


class Command(BaseCommand):
    help = "Load every album file in catalog/seed_data/ if the database is empty."

    def handle(self, *args: str, **options: str) -> None:
        if Artist.objects.exists():
            self.stdout.write("Database already has data, skipping seed.")
            return
        for seed_file in sorted(SEED_DATA_DIR.glob("*.json")):
            album = load_album_file(seed_file)
            self.stdout.write(self.style.SUCCESS(f"Seeded {album} from {seed_file.name}"))


@transaction.atomic
def load_album_file(seed_file: Path) -> Album:
    data = json.loads(seed_file.read_text(encoding="utf-8"))
    artist = get_or_create_artist(data["artist"])
    album = Album.objects.create(artist=artist, **data["album"])
    explained_numbers = {item["track_number"] for item in [*data.get("passages", []), *data.get("phrases", [])]}
    tracks_by_number = {
        track["track_number"]: Track.objects.create(
            album=album, breakdown_status=seeded_status(track["track_number"], explained_numbers), **track
        )
        for track in data["tracks"]
    }
    for term in data["terms"]:
        get_or_create_term(term)
    for passage in data.get("passages", []):
        create_passage(passage, tracks_by_number)
    for phrase in data.get("phrases", []):
        create_phrase(phrase, tracks_by_number)
    return album


def seeded_status(track_number: int, explained_numbers: set[int]) -> AnnotationStatus:
    return AnnotationStatus.DONE if track_number in explained_numbers else AnnotationStatus.NONE


def get_or_create_artist(artist_data: dict) -> Artist:
    artist, _ = Artist.objects.get_or_create(name=artist_data["name"], defaults=artist_data)
    return artist


def get_or_create_term(term_data: dict) -> Term:
    defaults = {**term_data, "sources": "\n".join(term_data["sources"])}
    term, _ = Term.objects.get_or_create(name=term_data["name"], defaults=defaults)
    return term


def create_passage(passage_data: dict, tracks_by_number: dict[int, Track]) -> Passage:
    fields = {key: value for key, value in passage_data.items() if key != "track_number"}
    passage = Passage(track=tracks_by_number[passage_data["track_number"]], **fields)
    passage.full_clean()
    passage.save()
    return passage


def create_phrase(phrase_data: dict, tracks_by_number: dict[int, Track]) -> Phrase:
    fields = {key: value for key, value in phrase_data.items() if key not in ("track_number", "term")}
    term = Term.objects.get(name=phrase_data["term"]) if phrase_data.get("term") else None
    phrase = Phrase(track=tracks_by_number[phrase_data["track_number"]], term=term, **fields)
    phrase.full_clean()
    phrase.save()
    return phrase
