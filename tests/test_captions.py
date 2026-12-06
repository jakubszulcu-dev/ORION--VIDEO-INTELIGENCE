from orion_video.captions import parse_caption_text


def test_parse_srt_cues_and_comma_milliseconds():
    content = """1
00:00:01,250 --> 00:00:02,500
First line
second line

2
00:00:03,000 --> 00:00:04,000
Another cue
"""
    cues = parse_caption_text(content)
    assert len(cues) == 2
    assert cues[0].start_seconds == 1.25
    assert cues[0].end_seconds == 2.5
    assert cues[0].text == "First line second line"


def test_parse_webvtt_and_ignore_bad_cue():
    content = """WEBVTT

00:00:01.000 --> 00:00:02.000
Hello

00:00:04.000 --> 00:00:04.000
Invalid duration
"""
    cues = parse_caption_text(content)
    assert len(cues) == 1
    assert cues[0].text == "Hello"


def test_parse_webvtt_short_timestamps_and_cue_settings():
    content = """WEBVTT

00:01.000 --> 00:02.500 align:start
Short timestamp cue
"""
    cues = parse_caption_text(content)
    assert len(cues) == 1
    assert cues[0].start_seconds == 1.0
    assert cues[0].end_seconds == 2.5


def test_empty_caption_file():
    assert parse_caption_text("WEBVTT\n\n") == []
