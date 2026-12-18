from django.test import SimpleTestCase

from annotations.lrc import LyricLine
from annotations.timing import find_fragment, keep_non_overlapping, opening_of, seconds_for
from catalog.models import Track

LONG_LINE = "Bring 'em a lot closer to the block where they pop toasters"


class TimingTests(SimpleTestCase):
    def test_seconds_from_synced_line(self) -> None:
        lines = [LyricLine(0, 1.0, "first"), LyricLine(1, 4.5, "second")]

        self.assertEqual(seconds_for(Track(duration_seconds=200), lines, 1), 4)

    def test_seconds_spread_for_plain_lyrics(self) -> None:
        lines = [LyricLine(index, None, f"line {index}") for index in range(4)]

        self.assertEqual(seconds_for(Track(duration_seconds=120), lines, 2), 60)

    def test_opening_of_cuts_at_word_boundary(self) -> None:
        opening = opening_of(LONG_LINE)

        self.assertEqual(opening, "Bring 'em a lot closer to the block")
        self.assertLessEqual(len(opening), 40)

    def test_opening_of_keeps_short_line(self) -> None:
        self.assertEqual(opening_of("Short line"), "Short line")

    def test_opening_of_cuts_single_long_word(self) -> None:
        self.assertEqual(opening_of("x" * 50), "x" * 40)

    def test_find_fragment_ignores_case(self) -> None:
        self.assertEqual(find_fragment("I penetrate Pop Culture", "pop culture"), 12)

    def test_find_fragment_missing(self) -> None:
        self.assertEqual(find_fragment("I penetrate pop culture", "toasters"), -1)

    def test_keep_non_overlapping_first_wins(self) -> None:
        self.assertEqual(keep_non_overlapping([(0, 10), (5, 12), (11, 15)]), [0, 2])
