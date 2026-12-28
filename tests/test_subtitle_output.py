"""Subtitle files must keep every spoken line and its time in real players."""
import shutil
import subprocess

import pytest

import subtitle_workflow as sw
import youtube_downloader as yt

SEGMENTS = [
    {'start': 0.0, 'end': 1.0, 'text': ' if x < 5 and x<y then R&D'},
    {'start': 1.0, 'end': 1.0, 'text': ''},  # Whisper clears zero-length segments like this
    {'start': 2.0, 'end': 3.0, 'text': 'first\n\nsecond'},
]
EXPECTED = ['if x < 5 and x<y then R&D', 'first\nsecond']


def test_srt_has_no_empty_cues_and_can_be_translated_later(tmp_path):
    path = tmp_path / 'video_EN.srt'
    yt.write_srt(str(path), SEGMENTS)
    document = sw.read_subtitles(str(path))
    assert document.texts == EXPECTED
    assert [cue.start for cue in document.cues] == ['00:00:00,000', '00:00:02,000']
    assert [block[0] for block in document.blocks] == ['1', '2']


def test_translated_texts_stay_with_their_segments(tmp_path):
    path = tmp_path / 'video_PL.srt'
    yt.write_srt(str(path), SEGMENTS, texts=['jeden', '', 'dwa\n\ntrzy'])
    document = sw.read_subtitles(str(path))
    assert [(cue.start, cue.text) for cue in document.cues] == [
        ('00:00:00,000', 'jeden'), ('00:00:02,000', 'dwa\ntrzy')]


def _srt_by_ffmpeg(path):
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg required')
    return subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-f', 'srt', '-'],
                          capture_output=True, text=True, encoding='utf-8', check=True).stdout


def test_vtt_less_than_sign_does_not_hide_the_rest_of_the_line(tmp_path):
    path = tmp_path / 'video_EN.vtt'
    yt.write_vtt(str(path), SEGMENTS)
    shown = _srt_by_ffmpeg(path)
    assert all(text in shown for text in EXPECTED)


def test_vtt_made_from_srt_escapes_only_bare_signs(tmp_path):
    source = tmp_path / 'in.srt'
    source.write_text('1\n00:00:00,000 --> 00:00:01,000\n<i>if x < 5</i> then stop\n', encoding='utf-8')
    document = sw.read_subtitles(str(source))
    output = document.render_vtt(document.texts)
    assert '<i>if x &lt; 5</i> then stop' in output
    (tmp_path / 'out.vtt').write_text(output, encoding='utf-8')
    assert 'then stop' in _srt_by_ffmpeg(tmp_path / 'out.vtt')
