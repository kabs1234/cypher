from django.test import SimpleTestCase

from annotations.lrc import LyricLine, parse_lrc, plain_lines

SYNCED_SAMPLE = "[ar:Someone]\n[00:01.50] one\n[00:00.20] zero\n[00:03.00]\n[01:02.00][01:10.00] twice"


class ParseLrcTests(SimpleTestCase):
    def test_sorts_lines_and_skips_metadata_and_blank_lines(self) -> None:
        lines = parse_lrc(SYNCED_SAMPLE)

        self.assertEqual([line.text for line in lines], ["zero", "one", "twice", "twice"])
        self.assertEqual([line.seconds for line in lines], [0.2, 1.5, 62.0, 70.0])
        self.assertEqual([line.index for line in lines], [0, 1, 2, 3])

    def test_empty_text_gives_no_lines(self) -> None:
        self.assertEqual(parse_lrc(""), [])


class PlainLinesTests(SimpleTestCase):
    def test_keeps_non_blank_lines_without_timing(self) -> None:
        self.assertEqual(plain_lines("a\n\n b "), [LyricLine(0, None, "a"), LyricLine(1, None, "b")])
