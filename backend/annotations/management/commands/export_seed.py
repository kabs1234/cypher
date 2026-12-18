import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandParser
from django.shortcuts import get_object_or_404

from annotations.models import Passage, Phrase
from annotations.timing import opening_of
from catalog.models import Album, Term, Track


class Command(BaseCommand):
    help = "Write an album's tracks, passages, phrases and their terms as a seed file, without line translations."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--album", type=int, required=True, help="Id of the album to export.")
        parser.add_argument("--output", type=Path, required=True, help="Where to write the JSON file.")

    def handle(self, *args: str, **options: object) -> None:
        album = get_object_or_404(Album.objects.select_related("artist"), pk=options["album"])
        output: Path = options["output"]
        output.write_text(json.dumps(export_album(album), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Wrote {album} to {output}"))


def export_album(album: Album) -> dict:
    phrases = Phrase.objects.filter(track__album=album).select_related("track", "term").order_by(
        "track__track_number", "line_index", "origin", "id"
    )
    passages = Passage.objects.filter(track__album=album).select_related("track").order_by(
        "track__track_number", "first_line"
    )
    term_ids = {phrase.term_id for phrase in phrases if phrase.term_id is not None}
    return {
        "artist": {
            "name": album.artist.name,
            "city_region": album.artist.city_region,
            "active_since": album.artist.active_since,
            "bio": album.artist.bio,
        },
        "album": {
            "title": album.title,
            "release_year": album.release_year,
            "overview_status": album.overview_status,
            "overview": album.overview,
        },
        "tracks": [export_track(track) for track in album.tracks.order_by("track_number")],
        "terms": [export_term(term) for term in Term.objects.filter(pk__in=term_ids).order_by("name")],
        "passages": [export_passage(passage) for passage in passages],
        "phrases": [export_phrase(phrase) for phrase in phrases],
    }


def export_track(track: Track) -> dict:
    return {
        "track_number": track.track_number,
        "title": track.title,
        "duration_seconds": track.duration_seconds,
        "lrclib_id": track.lrclib_id,
    }


def export_term(term: Term) -> dict:
    return {
        "name": term.name,
        "type": term.type,
        "explanation": term.explanation,
        "explanation_ru": term.explanation_ru,
        "sources": term.sources.splitlines(),
        "notes": term.notes,
    }


def export_passage(passage: Passage) -> dict:
    return {
        "track_number": passage.track.track_number,
        "first_line": passage.first_line,
        "last_line": passage.last_line,
        "seconds": passage.seconds,
        "first_line_text": opening_of(passage.first_line_text),
        "wordplay": passage.wordplay,
        "meaning": passage.meaning,
        "interpretation": passage.interpretation,
    }


def export_phrase(phrase: Phrase) -> dict:
    return {
        "track_number": phrase.track.track_number,
        "line_index": phrase.line_index,
        "seconds": phrase.seconds,
        "original": phrase.original,
        "translated": phrase.translated,
        "note": phrase.note,
        "term": None if phrase.term is None else phrase.term.name,
        "origin": phrase.origin,
    }
