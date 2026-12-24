from auto_captions import rolling_vtt
from jotalong_core.models import Cue
from jotalong_core.speech.vosk import split_on_pauses
from jotalong_core.timeline import (
    merge_ranges,
    merge_rolling,
    merge_sources,
    only_watched,
    parse_subtitles,
    to_sentences,
    without_words,
)


def test_rolling_captions_are_unrolled():
    sentences = to_sentences(merge_sources(parse_subtitles(rolling_vtt())))
    text = " ".join(s.text for s in sentences)
    assert text.count("isolated folder") == 1
    assert "A virtual environment is an isolated folder that holds its own python interpreter" in text


def test_growing_line_is_kept_once_with_its_first_time():
    cues = [Cue(1, 2, "A Pod", "dom"), Cue(1.5, 3, "A Pod wraps", "dom"), Cue(2, 4, "A Pod wraps containers", "dom")]
    assert [(c.start, c.end, c.text) for c in merge_sources(cues)] == [(1, 4, "A Pod wraps containers")]


def test_rewatching_does_not_repeat_the_transcript():
    first = [Cue(10, 13, "Services find Pods by label", "dom"), Cue(13, 16, "Labels are key value pairs", "dom")]
    again = [Cue(10.4, 13.2, "Services find Pods by label", "dom"), Cue(13.3, 16, "Labels are key value pairs.", "dom")]
    assert len(merge_sources(first + again)) == 2


def test_same_words_later_in_the_lesson_are_kept():
    cues = [Cue(10, 12, "Now run the tests again", "track"), Cue(80, 82, "Now run the tests again", "track")]
    assert len(merge_sources(cues)) == 2


def test_best_source_wins_and_others_fill_gaps():
    cues = [
        Cue(0, 5, "exact words", "track"),
        Cue(1, 4, "inexact worlds", "speech"),
        Cue(30, 34, "only heard here", "speech"),
    ]
    assert [c.text for c in merge_sources(cues)] == ["exact words", "only heard here"]


def test_only_watched_parts_count():
    cues = [Cue(t, t + 2, str(t)) for t in range(0, 100, 10)]
    assert [c.text for c in only_watched(cues, [(28, 42)])] == ["30", "40"]
    assert len(only_watched(cues, [])) == 10


def test_ranges_merge():
    assert merge_ranges([(5, 9), (0, 5.5), (20, 21), (3, 3)]) == [(0, 9), (20, 21)]


def test_subtitle_formats():
    srt = "1\r\n00:00:01,500 --> 00:00:03,000\r\n<i>Hello</i> &amp; welcome\r\n\r\n2\r\n01:00:00,000 --> 01:00:01,000\r\n[Music]\r\n"
    assert [(c.start, c.end) for c in parse_subtitles(srt)] == [(1.5, 3.0)]
    assert parse_subtitles("WEBVTT\n\nNOTE x\n\n00:01.000 --> 00:02.000 align:start\nHi\n")[0].text == "Hi"


def test_sentences_keep_versions_and_abbreviations_whole():
    cues = [Cue(0, 6, "Install version 3.12 first. Use a tool, e.g. pip, to do it. Then restart.")]
    assert [s.text for s in to_sentences(cues)] == [
        "Install version 3.12 first.",
        "Use a tool, e.g. pip, to do it.",
        "Then restart.",
    ]


def test_speech_without_punctuation_splits_on_pauses():
    words = [("pods", 0, 0.4), ("restart", 0.45, 0.9), ("services", 1.6, 2), ("route", 2.1, 2.5)]
    cues = split_on_pauses([{"word": w, "start": a, "end": b} for w, a, b in words])
    assert [c.text for c in cues] == ["pods restart", "services route"]


def test_rolling_captions_with_signs_and_curly_apostrophes():
    cues = [Cue(0, 3, "that’s the cost & time we need"), Cue(2, 6, "cost & time we need and it’s fine")]
    assert " ".join(c.text for c in merge_rolling(cues)) == "that’s the cost & time we need and it’s fine"


def test_stretches_without_words_are_found():
    cues = [Cue(t, t + 5, "Some words") for t in range(0, 80, 6)]
    assert without_words(cues, [(0, 390)], 391) == [(83, 390)]
    assert without_words(cues, [], 391) == [(83, 391)]
    assert without_words(cues, [(0, 85)], 391) == []  # the rest was not watched, and the note says that already
    assert without_words([*cues, Cue(130, 135, "after a pause")], [(0, 140)], 391) == []
    assert without_words(cues, [], None) == []


def test_a_caption_that_never_ends_hides_nothing():
    drawn = [Cue(t, t + 5, f"Sentence number {t}", "dom") for t in range(0, 300, 6)]
    merged = merge_sources([Cue(0, 390, "Phishing", "track"), *drawn])
    assert merged[-1].text == "Sentence number 294"
